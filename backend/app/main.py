"""FastAPI application entry point and thin route handlers (zero business logic in routes)."""

import asyncio
from contextlib import asynccontextmanager
import logging
from pathlib import Path
import time
import uuid

from fastapi import Depends, FastAPI, File, HTTPException, Request, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.auth import create_access_token, get_current_user, hash_password, verify_password
from app.config import Settings, get_settings
from app.db import DatabaseStore, InMemoryStore, NeonPostgresStore
from app.generation import GenerationResult, generate_grounded_answer
from app.guardrails import (
    GuardrailBlockedError,
    QueryValidationError,
    scan_and_sanitize_chunks,
    validate_query_input,
)
from app.ingestion.chunker import chunk_structure_aware
from app.ingestion.parsers import (
    BadDocumentError,
    UnsupportedFileTypeError,
    compute_sha256,
    parse_document,
)
from app.observability import Tracer, metrics_collector
from app.retrieval import (
    InMemoryVectorStore,
    QdrantVectorStore,
    RateLimitExceededError,
    UpstreamUnavailableError,
    VectorStoreProtocol,
    embed_texts,
)
from app.schemas import (
    AskRequest,
    AskResponse,
    DocumentListResponse,
    DocumentOut,
    ErrorResponse,
    HealthResponse,
    LoginRequest,
    MetricsResponse,
    SignupRequest,
    TokenResponse,
    UploadResponse,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("rag.api")


async def _read_upload_bounded(upload: UploadFile, max_bytes: int) -> bytes:
    """Stream upload in 1 MB slices to reject oversized payloads before filling 512 MB RAM."""
    chunks: list[bytes] = []
    total = 0
    while True:
        piece = await upload.read(1024 * 1024)
        if not piece:
            break
        total += len(piece)
        if total > max_bytes:
            limit_mb = max_bytes // (1024 * 1024)
            raise BadDocumentError(f"File exceeds maximum size limit ({limit_mb} MB).")
        chunks.append(piece)
    return b"".join(chunks)


def create_app(
    custom_db: DatabaseStore | None = None,
    custom_vectors: VectorStoreProtocol | None = None,
    custom_settings: Settings | None = None,
) -> FastAPI:
    """Application factory supporting both live cloud stores and test dependency overrides."""
    settings = custom_settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if custom_db is not None:
            db_store: DatabaseStore = custom_db
        elif settings.database_url:
            db_store = NeonPostgresStore(settings.database_url)
        else:
            logger.warning("DATABASE_URL unset: falling back to InMemoryStore for local demo.")
            db_store = InMemoryStore()

        if custom_vectors is not None:
            vector_store: VectorStoreProtocol = custom_vectors
        elif settings.qdrant_url and settings.qdrant_api_key:
            vector_store = QdrantVectorStore(settings)
        else:
            logger.warning("QDRANT_URL/API_KEY unset: falling back to InMemoryVectorStore for local demo.")
            vector_store = InMemoryVectorStore()

        await asyncio.gather(db_store.init(), vector_store.init())

        app.state.settings = settings
        app.state.db = db_store
        app.state.vectors = vector_store
        app.state.tracer = Tracer(settings)
        yield
        await db_store.close()
        app.state.tracer.flush()

    app = FastAPI(
        title="Zero-Cost Production RAG Service",
        description="Layered FastAPI RAG API with multi-format ingestion, guardrails, citations, and JWT isolation.",
        version="2.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(GZipMiddleware, minimum_size=500)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def request_logging_middleware(request: Request, call_next):
        request_id = str(uuid.uuid4())[:8]
        request.state.request_id = request_id
        start = time.perf_counter()
        response = await call_next(request)
        latency_ms = round((time.perf_counter() - start) * 1000, 2)
        response.headers["X-Request-ID"] = request_id
        is_error = response.status_code >= 400
        in_tok = getattr(request.state, "in_tokens", 0)
        out_tok = getattr(request.state, "out_tokens", 0)
        if not request.url.path.startswith(("/health", "/metrics", "/docs", "/openapi.json")):
            metrics_collector.record_request(
                latency_ms=latency_ms,
                is_error=is_error,
                input_tokens=in_tok,
                output_tokens=out_tok,
            )
        logger.info(
            "req_id=%s method=%s path=%s status=%s latency_ms=%.1f",
            request_id,
            request.method,
            request.url.path,
            response.status_code,
            latency_ms,
        )
        return response

    @app.exception_handler(HTTPException)
    async def http_exc_handler(request: Request, exc: HTTPException):
        req_id = getattr(request.state, "request_id", None)
        return JSONResponse(
            status_code=exc.status_code,
            content=ErrorResponse(error="request_error", detail=str(exc.detail), request_id=req_id).model_dump(),
        )

    def get_db(request: Request) -> DatabaseStore:
        return request.app.state.db

    def get_vectors(request: Request) -> VectorStoreProtocol:
        return request.app.state.vectors

    def get_app_settings(request: Request) -> Settings:
        return request.app.state.settings

    @app.get("/health", response_model=HealthResponse, tags=["Operations"])
    async def health(
        db: DatabaseStore = Depends(get_db),
        vectors: VectorStoreProtocol = Depends(get_vectors),
        cfg: Settings = Depends(get_app_settings),
    ) -> HealthResponse:
        """Check connectivity to Neon Postgres, Qdrant Vector DB, and active LLM mode."""
        db_status, vec_status = await asyncio.gather(db.health_check(), vectors.health_check())
        llm_mode = "ollama-local" if cfg.use_ollama else "groq-primary+gemini-failover"
        overall = "ok" if "ok" in db_status and "ok" in vec_status else "degraded"
        return HealthResponse(status=overall, database=db_status, vector_db=vec_status, llm_mode=llm_mode)

    @app.get("/metrics", response_model=MetricsResponse, tags=["Operations"])
    async def metrics() -> MetricsResponse:
        """Return rolling p50/p95 latency, token counts, cost, and error rate."""
        return MetricsResponse(**metrics_collector.snapshot())

    @app.post(
        "/auth/signup",
        response_model=TokenResponse,
        status_code=status.HTTP_201_CREATED,
        tags=["Authentication"],
    )
    async def signup(
        payload: SignupRequest,
        db: DatabaseStore = Depends(get_db),
        cfg: Settings = Depends(get_app_settings),
    ) -> TokenResponse:
        """Register a new user account with Argon2id password hashing and issue a JWT."""
        existing = await db.get_user_by_email(payload.email)
        if existing:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email is already registered.")
        user = await db.create_user(email=payload.email, password_hash=hash_password(payload.password))
        token = create_access_token(user_id=user["id"], email=user["email"], settings=cfg)
        return TokenResponse(access_token=token, user_id=user["id"], email=user["email"])

    @app.post("/auth/login", response_model=TokenResponse, tags=["Authentication"])
    async def login(
        payload: LoginRequest,
        db: DatabaseStore = Depends(get_db),
        cfg: Settings = Depends(get_app_settings),
    ) -> TokenResponse:
        """Authenticate an existing user and return a JWT access token."""
        user = await db.get_user_by_email(payload.email)
        if not user or not verify_password(payload.password, user["password_hash"]):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")
        token = create_access_token(user_id=user["id"], email=user["email"], settings=cfg)
        return TokenResponse(access_token=token, user_id=user["id"], email=user["email"])

    @app.post(
        "/documents",
        response_model=UploadResponse,
        status_code=status.HTTP_201_CREATED,
        tags=["Documents"],
    )
    async def upload_document(
        request: Request,
        file: UploadFile = File(...),
        current_user: dict[str, str] = Depends(get_current_user),
        db: DatabaseStore = Depends(get_db),
        vectors: VectorStoreProtocol = Depends(get_vectors),
        cfg: Settings = Depends(get_app_settings),
    ) -> UploadResponse:
        """Upload, parse, chunk, scan, embed, and store a document with duplicate detection."""
        user_id = current_user["user_id"]
        filename = file.filename or "uploaded_file"

        try:
            raw_bytes = await _read_upload_bounded(file, cfg.max_file_size_bytes)
            file_type, sections = parse_document(
                filename=filename,
                raw_bytes=raw_bytes,
                allowed_extensions=cfg.allowed_extensions,
                max_file_size_bytes=cfg.max_file_size_bytes,
                max_pdf_pages=cfg.max_pdf_pages,
                min_chars_per_pdf_page=cfg.min_chars_per_pdf_page,
            )
        except UnsupportedFileTypeError as exc:
            raise HTTPException(status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail=str(exc)) from exc
        except BadDocumentError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

        sha256_hash = compute_sha256(raw_bytes)
        if await db.get_document_by_hash(user_id=user_id, sha256_hash=sha256_hash):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Duplicate document: '{filename}' has already been uploaded.",
            )

        doc_id = str(uuid.uuid4())
        chunks = chunk_structure_aware(
            sections=sections,
            doc_id=doc_id,
            user_id=user_id,
            filename=filename,
            sha256_hash=sha256_hash,
            max_tokens=cfg.chunk_size_tokens,
            overlap_ratio=cfg.chunk_overlap_ratio,
        )
        warnings = scan_and_sanitize_chunks(chunks)

        tracer: Tracer = request.app.state.tracer
        with tracer.span("document_ingestion", {"filename": filename, "chunks": len(chunks)}):
            try:
                embeddings = await embed_texts(
                    [c.text for c in chunks],
                    settings=cfg,
                    task_type="RETRIEVAL_DOCUMENT",
                )
                await vectors.upsert_chunks(chunks, embeddings)
                try:
                    await db.create_document(
                        doc_id=doc_id,
                        user_id=user_id,
                        filename=filename,
                        file_type=file_type,
                        file_size_bytes=len(raw_bytes),
                        sha256_hash=sha256_hash,
                        chunk_count=len(chunks),
                    )
                except Exception:
                    await vectors.delete_by_document(user_id=user_id, doc_id=doc_id)
                    raise
            except RateLimitExceededError as exc:
                raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=str(exc)) from exc
            except UpstreamUnavailableError as exc:
                raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc

        return UploadResponse(
            doc_id=doc_id,
            filename=filename,
            file_type=file_type,
            file_size_bytes=len(raw_bytes),
            chunk_count=len(chunks),
            warnings=warnings,
        )

    @app.get("/documents", response_model=DocumentListResponse, tags=["Documents"])
    async def list_documents(
        current_user: dict[str, str] = Depends(get_current_user),
        db: DatabaseStore = Depends(get_db),
    ) -> DocumentListResponse:
        """List all documents uploaded by the authenticated user."""
        rows = await db.list_documents(user_id=current_user["user_id"])
        docs = [DocumentOut(**row) for row in rows]
        return DocumentListResponse(documents=docs, total=len(docs))

    @app.delete(
        "/documents/{doc_id}",
        status_code=status.HTTP_204_NO_CONTENT,
        tags=["Documents"],
    )
    async def delete_document(
        doc_id: str,
        current_user: dict[str, str] = Depends(get_current_user),
        db: DatabaseStore = Depends(get_db),
        vectors: VectorStoreProtocol = Depends(get_vectors),
    ) -> None:
        """Delete a document and wipe all its vectors from Qdrant (HTTP 204)."""
        user_id = current_user["user_id"]
        doc = await db.get_document(user_id=user_id, doc_id=doc_id)
        if not doc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

        try:
            await vectors.delete_by_document(user_id=user_id, doc_id=doc_id)
        except UpstreamUnavailableError as exc:
            raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc

        await db.delete_document(user_id=user_id, doc_id=doc_id)

    @app.post("/ask", response_model=AskResponse, tags=["RAG Question Answering"])
    async def ask_question(
        request: Request,
        payload: AskRequest,
        current_user: dict[str, str] = Depends(get_current_user),
        vectors: VectorStoreProtocol = Depends(get_vectors),
        cfg: Settings = Depends(get_app_settings),
    ) -> AskResponse:
        """Screen input, retrieve relevant chunks, and generate a cited grounded answer."""
        start = time.perf_counter()
        req_id = getattr(request.state, "request_id", str(uuid.uuid4())[:8])
        user_id = current_user["user_id"]

        try:
            clean_question = await validate_query_input(payload.question, settings=cfg)
        except QueryValidationError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except GuardrailBlockedError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

        tracer: Tracer = request.app.state.tracer
        with tracer.span("rag_ask", {"user_id": user_id, "question_len": len(clean_question)}):
            try:
                if await vectors.count_user_chunks(user_id) == 0:
                    retrieved = []
                else:
                    query_vecs = await embed_texts([clean_question], settings=cfg, task_type="RETRIEVAL_QUERY")
                    retrieved = await vectors.search(
                        query_vector=query_vecs[0],
                        user_id=user_id,
                        top_k=cfg.top_k,
                        score_threshold=cfg.similarity_threshold,
                        doc_ids=payload.doc_ids,
                    )
                gen = await generate_grounded_answer(
                    question=clean_question,
                    retrieved_chunks=retrieved,
                    settings=cfg,
                )
            except RateLimitExceededError as exc:
                raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=str(exc)) from exc
            except UpstreamUnavailableError as exc:
                raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc

        if isinstance(gen, GenerationResult):
            answer, citations, refused, model_used, in_tok, out_tok = (
                gen.answer,
                gen.citations,
                gen.refused,
                gen.model_used,
                gen.input_tokens,
                gen.output_tokens,
            )
            answer_source = gen.answer_source
            web_search_used = gen.web_search_used
            web_search_latency_ms = gen.web_search_latency_ms
            web_sources = gen.web_sources
        else:
            answer, citations, refused, model_used, in_tok, out_tok = gen
            answer_source = "none" if refused else "documents"
            web_search_used = False
            web_search_latency_ms = 0
            web_sources = []

        latency = int((time.perf_counter() - start) * 1000)
        request.state.in_tokens = in_tok
        request.state.out_tokens = out_tok
        return AskResponse(
            answer=answer,
            citations=citations,
            retrieved_chunks=retrieved,
            chunk_count=len(retrieved),
            refused=refused,
            model_used=model_used,
            latency_ms=latency,
            request_id=req_id,
            answer_source=answer_source,
            web_search_used=web_search_used,
            web_search_latency_ms=web_search_latency_ms,
            web_sources=web_sources,
        )

    # Serve built React portal from the same origin in container/production deployments
    app_root = Path(__file__).resolve()
    for static_dir in (app_root.parents[1] / "frontend_dist", app_root.parents[2] / "frontend" / "dist"):
        if (static_dir / "index.html").is_file():
            app.mount("/", StaticFiles(directory=static_dir, html=True), name="frontend")
            break

    return app


app = create_app()
