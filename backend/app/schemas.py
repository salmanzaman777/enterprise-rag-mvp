"""Pydantic request and response schemas for Swagger/OpenAPI and type safety."""

from typing import Literal

from pydantic import BaseModel, EmailStr, Field


class SignupRequest(BaseModel):
    """Payload to register a new user account."""

    email: EmailStr = Field(..., examples=["salman@novacloud.io"])
    password: str = Field(..., min_length=8, max_length=128, examples=["StrongPass!2026"])


class LoginRequest(BaseModel):
    """Payload to authenticate and receive a JWT access token."""

    email: EmailStr = Field(..., examples=["salman@novacloud.io"])
    password: str = Field(..., min_length=1, max_length=128, examples=["StrongPass!2026"])


class TokenResponse(BaseModel):
    """JWT authentication response."""

    access_token: str
    token_type: str = "bearer"
    user_id: str
    email: str


class DocumentOut(BaseModel):
    """Metadata representation of an uploaded document."""

    doc_id: str
    filename: str
    file_type: str
    file_size_bytes: int
    chunk_count: int
    created_at: str


class UploadResponse(BaseModel):
    """Response returned after successful document ingestion (HTTP 201)."""

    doc_id: str
    filename: str
    file_type: str
    file_size_bytes: int
    chunk_count: int
    warnings: list[str] = Field(default_factory=list)


class DocumentListResponse(BaseModel):
    """List of documents belonging to the authenticated user."""

    documents: list[DocumentOut]
    total: int


class AskRequest(BaseModel):
    """Question payload sent to the RAG endpoint."""

    question: str = Field(
        ...,
        examples=["What is the meal reimbursement cap for business travel?"],
    )
    doc_ids: list[str] | None = Field(
        default=None,
        description="Optional list of document IDs to restrict search scope.",
        examples=[None],
    )


class RetrievedChunk(BaseModel):
    """A single retrieved passage with exact similarity score and metadata."""

    chunk_id: int = Field(..., description="1-based citation index for this answer")
    doc_id: str
    filename: str
    page_or_section: str
    chunk_position: int
    text: str
    score: float = Field(..., description="Cosine similarity score in [0, 1]")


class Citation(BaseModel):
    """Verified reference linking a claim in the answer to a retrieved chunk."""

    chunk_id: int
    doc_id: str
    filename: str
    page_or_section: str


class WebSource(BaseModel):
    """Web search result returned separately from document citations."""

    title: str
    url: str
    snippet: str


class AskResponse(BaseModel):
    """Grounded RAG answer with verified citations and retrieved chunk transparency."""

    answer: str
    citations: list[Citation]
    retrieved_chunks: list[RetrievedChunk]
    chunk_count: int
    refused: bool
    model_used: str
    latency_ms: int
    request_id: str
    answer_source: Literal["documents", "web", "none"] = "documents"
    web_search_used: bool = False
    web_search_latency_ms: int = 0
    web_sources: list[WebSource] = Field(default_factory=list)


class HealthResponse(BaseModel):
    """Service health check payload."""

    status: str
    database: str
    vector_db: str
    llm_mode: str


class MetricsResponse(BaseModel):
    """Rolling observability metrics (p50/p95 latency, token usage, cost, error rate)."""

    total_requests: int
    error_count: int
    error_rate: float
    latency_p50_ms: float
    latency_p95_ms: float
    total_input_tokens: int
    total_output_tokens: int
    estimated_cost_usd: float


class ErrorResponse(BaseModel):
    """Standardized API error payload."""

    error: str
    detail: str
    request_id: str | None = None
