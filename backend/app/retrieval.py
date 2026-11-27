"""Embedding generation (Google gemini-embedding-001) and Qdrant Cloud vector retrieval."""

import asyncio
import logging
import math
from typing import Any, Protocol
import uuid

from google import genai
from google.genai import types
from qdrant_client import AsyncQdrantClient
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    MatchAny,
    MatchValue,
    PayloadSchemaType,
    PointStruct,
    VectorParams,
)

from app.config import Settings
from app.ingestion.chunker import TextChunk
from app.schemas import RetrievedChunk

logger = logging.getLogger("rag.retrieval")


class RateLimitExceededError(Exception):
    """Raised when an upstream embedding/LLM/vector API returns 429 (HTTP 429)."""


class UpstreamUnavailableError(Exception):
    """Raised when Qdrant, Gemini, or LLM API times out or is unavailable (HTTP 503)."""


class VectorStoreProtocol(Protocol):
    """Interface for vector storage backends (Qdrant Cloud or in-memory test double)."""

    async def init(self) -> None: ...
    async def health_check(self) -> str: ...
    async def upsert_chunks(self, chunks: list[TextChunk], vectors: list[list[float]]) -> None: ...
    async def search(
        self,
        query_vector: list[float],
        user_id: str,
        top_k: int,
        score_threshold: float,
        doc_ids: list[str] | None = None,
    ) -> list[RetrievedChunk]: ...
    async def delete_by_document(self, user_id: str, doc_id: str) -> None: ...
    async def count_user_chunks(self, user_id: str) -> int: ...


def normalize_l2(vector: list[float]) -> list[float]:
    """L2-normalize truncated MRL vectors so Cosine similarity is exact."""
    norm = math.sqrt(sum(x * x for x in vector))
    if norm == 0.0:
        return vector
    return [x / norm for x in vector]


async def embed_texts(
    texts: list[str],
    settings: Settings,
    task_type: str = "RETRIEVAL_DOCUMENT",
) -> list[list[float]]:
    """Generate normalized 768-dim embeddings via gemini-embedding-001 with batching and retries."""
    if not texts:
        return []
    if not settings.gemini_api_key:
        raise UpstreamUnavailableError("GEMINI_API_KEY is not configured for embeddings.")

    client = genai.Client(api_key=settings.gemini_api_key)
    all_vectors: list[list[float]] = []

    async with client.aio as aclient:
        for start in range(0, len(texts), settings.embed_batch_size):
            batch = texts[start : start + settings.embed_batch_size]
            last_exc: Exception | None = None

            for attempt in range(settings.max_retries + 1):
                try:
                    response = await asyncio.wait_for(
                        aclient.models.embed_content(
                            model=settings.gemini_embed_model,
                            contents=batch,
                            config=types.EmbedContentConfig(
                                output_dimensionality=settings.embed_dimensions,
                                task_type=task_type,
                            ),
                        ),
                        timeout=settings.external_timeout_seconds,
                    )
                    for emb in response.embeddings:
                        all_vectors.append(normalize_l2(list(emb.values)))
                    last_exc = None
                    break
                except asyncio.TimeoutError as exc:
                    last_exc = exc
                except Exception as exc:
                    msg = str(exc).lower()
                    if "api_key_invalid" in msg or "401" in msg or "403" in msg:
                        raise UpstreamUnavailableError(f"Embedding API authentication failed: {exc}") from exc
                    if "429" in msg or "resource_exhausted" in msg or "quota" in msg:
                        if attempt == settings.max_retries:
                            raise RateLimitExceededError("Embedding API rate limit exceeded.") from exc
                    last_exc = exc

                await asyncio.sleep(0.5 * (2**attempt))

            if last_exc is not None:
                raise UpstreamUnavailableError(f"Embedding service unavailable: {last_exc}") from last_exc

    return all_vectors


class QdrantVectorStore:
    """Async Qdrant Cloud vector repository with strict per-user isolation."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client = AsyncQdrantClient(
            url=settings.qdrant_url,
            api_key=settings.qdrant_api_key,
            timeout=settings.external_timeout_seconds,
            prefer_grpc=False,  # REST over HTTPS avoids gRPC RAM overhead on Render 512MB
        )

    async def init(self) -> None:
        exists = await self._client.collection_exists(self._settings.qdrant_collection)
        if not exists:
            await self._client.create_collection(
                collection_name=self._settings.qdrant_collection,
                vectors_config=VectorParams(
                    size=self._settings.embed_dimensions,
                    distance=Distance.COSINE,
                ),
            )
        # Ensure payload indexes exist for strict filtered queries in Qdrant Cloud
        async def _ensure_index(field_name: str) -> None:
            try:
                await self._client.create_payload_index(
                    collection_name=self._settings.qdrant_collection,
                    field_name=field_name,
                    field_schema=PayloadSchemaType.KEYWORD,
                )
            except Exception:
                pass

        await asyncio.gather(_ensure_index("user_id"), _ensure_index("doc_id"))

    async def health_check(self) -> str:
        try:
            await self._client.get_collections()
            return "ok"
        except Exception as exc:
            logger.warning("Qdrant health check failed: %s", exc)
            return "unavailable"

    async def upsert_chunks(self, chunks: list[TextChunk], vectors: list[list[float]]) -> None:
        points = [
            PointStruct(
                id=str(uuid.uuid5(uuid.NAMESPACE_DNS, f"{chunk.doc_id}:{chunk.chunk_position}")),
                vector=vec,
                payload={
                    "doc_id": chunk.doc_id,
                    "user_id": chunk.user_id,
                    "filename": chunk.filename,
                    "page_or_section": chunk.page_or_section,
                    "chunk_position": chunk.chunk_position,
                    "sha256_hash": chunk.sha256_hash,
                    "text": chunk.text,
                },
            )
            for chunk, vec in zip(chunks, vectors, strict=True)
        ]
        try:
            await self._client.upsert(
                collection_name=self._settings.qdrant_collection,
                points=points,
                wait=True,
            )
        except Exception as exc:
            raise UpstreamUnavailableError(f"Vector DB upsert failed: {exc}") from exc

    async def search(
        self,
        query_vector: list[float],
        user_id: str,
        top_k: int,
        score_threshold: float,
        doc_ids: list[str] | None = None,
    ) -> list[RetrievedChunk]:
        must_filters: list[Any] = [FieldCondition(key="user_id", match=MatchValue(value=user_id))]
        if doc_ids:
            must_filters.append(FieldCondition(key="doc_id", match=MatchAny(any=doc_ids)))

        try:
            response = await self._client.query_points(
                collection_name=self._settings.qdrant_collection,
                query=query_vector,
                query_filter=Filter(must=must_filters),
                limit=top_k,
                score_threshold=score_threshold,
                with_payload=True,
            )
        except Exception as exc:
            raise UpstreamUnavailableError(f"Vector DB search failed: {exc}") from exc

        results: list[RetrievedChunk] = []
        for idx, hit in enumerate(response.points, start=1):
            payload = hit.payload or {}
            results.append(
                RetrievedChunk(
                    chunk_id=idx,
                    doc_id=str(payload.get("doc_id", "")),
                    filename=str(payload.get("filename", "")),
                    page_or_section=str(payload.get("page_or_section", "")),
                    chunk_position=int(payload.get("chunk_position", 0)),
                    text=str(payload.get("text", "")),
                    score=round(float(hit.score), 4),
                )
            )
        return results

    async def delete_by_document(self, user_id: str, doc_id: str) -> None:
        try:
            await self._client.delete(
                collection_name=self._settings.qdrant_collection,
                points_selector=Filter(
                    must=[
                        FieldCondition(key="user_id", match=MatchValue(value=user_id)),
                        FieldCondition(key="doc_id", match=MatchValue(value=doc_id)),
                    ]
                ),
                wait=True,
            )
        except Exception as exc:
            raise UpstreamUnavailableError(f"Vector DB delete failed: {exc}") from exc

    async def count_user_chunks(self, user_id: str) -> int:
        try:
            res = await self._client.count(
                collection_name=self._settings.qdrant_collection,
                count_filter=Filter(must=[FieldCondition(key="user_id", match=MatchValue(value=user_id))]),
                exact=True,
            )
            return int(res.count)
        except Exception:
            return 0


class InMemoryVectorStore:
    """Pure-Python Cosine vector store for automated pytest tests and offline runs."""

    def __init__(self) -> None:
        self._items: list[tuple[TextChunk, list[float]]] = []

    async def init(self) -> None:
        return None

    async def health_check(self) -> str:
        return "ok (in-memory)"

    async def upsert_chunks(self, chunks: list[TextChunk], vectors: list[list[float]]) -> None:
        for chunk, vec in zip(chunks, vectors, strict=True):
            self._items.append((chunk, normalize_l2(vec)))

    @staticmethod
    def _cosine(a: list[float], b: list[float]) -> float:
        dot = sum(x * y for x, y in zip(a, b))
        na = math.sqrt(sum(x * x for x in a))
        nb = math.sqrt(sum(y * y for y in b))
        return dot / (na * nb) if na and nb else 0.0

    async def search(
        self,
        query_vector: list[float],
        user_id: str,
        top_k: int,
        score_threshold: float,
        doc_ids: list[str] | None = None,
    ) -> list[RetrievedChunk]:
        q_norm = normalize_l2(query_vector)
        scored: list[tuple[float, TextChunk]] = []
        for chunk, vec in self._items:
            if chunk.user_id != user_id:
                continue
            if doc_ids and chunk.doc_id not in doc_ids:
                continue
            sim = self._cosine(q_norm, vec)
            if sim >= score_threshold:
                scored.append((sim, chunk))

        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [
            RetrievedChunk(
                chunk_id=idx,
                doc_id=chunk.doc_id,
                filename=chunk.filename,
                page_or_section=chunk.page_or_section,
                chunk_position=chunk.chunk_position,
                text=chunk.text,
                score=round(sim, 4),
            )
            for idx, (sim, chunk) in enumerate(scored[:top_k], start=1)
        ]

    async def delete_by_document(self, user_id: str, doc_id: str) -> None:
        self._items = [
            (chunk, vec)
            for chunk, vec in self._items
            if not (chunk.user_id == user_id and chunk.doc_id == doc_id)
        ]

    async def count_user_chunks(self, user_id: str) -> int:
        return sum(1 for chunk, _ in self._items if chunk.user_id == user_id)
