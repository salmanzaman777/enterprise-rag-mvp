"""Database layer supporting Neon Serverless Postgres (asyncpg) and an in-memory test store."""

from datetime import datetime, timezone
import logging
from typing import Any, Protocol
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse
import uuid

import asyncpg

logger = logging.getLogger("rag.db")


class DatabaseStore(Protocol):
    """Repository interface for user accounts and document metadata."""

    async def init(self) -> None: ...
    async def close(self) -> None: ...
    async def health_check(self) -> str: ...
    async def get_user_by_email(self, email: str) -> dict[str, Any] | None: ...
    async def create_user(self, email: str, password_hash: str) -> dict[str, Any]: ...
    async def get_document_by_hash(self, user_id: str, sha256_hash: str) -> dict[str, Any] | None: ...
    async def create_document(
        self,
        doc_id: str,
        user_id: str,
        filename: str,
        file_type: str,
        file_size_bytes: int,
        sha256_hash: str,
        chunk_count: int,
    ) -> dict[str, Any]: ...
    async def list_documents(self, user_id: str) -> list[dict[str, Any]]: ...
    async def get_document(self, user_id: str, doc_id: str) -> dict[str, Any] | None: ...
    async def delete_document(self, user_id: str, doc_id: str) -> bool: ...


def _normalize_neon_dsn(dsn: str) -> str:
    """Strip parameters asyncpg rejects (like channel_binding) while preserving SSL."""
    parsed = urlparse(dsn)
    filtered_qs = [(k, v) for k, v in parse_qsl(parsed.query) if k not in {"channel_binding", "sslmode"}]
    return urlunparse(parsed._replace(query=urlencode(filtered_qs)))


class NeonPostgresStore:
    """Async PostgreSQL repository backed by Neon Serverless Postgres."""

    def __init__(self, database_url: str) -> None:
        self._raw_url = database_url
        self._dsn = _normalize_neon_dsn(database_url)
        self._pool: asyncpg.Pool | None = None

    async def init(self) -> None:
        if not self._raw_url:
            raise RuntimeError("DATABASE_URL is not configured.")
        use_ssl = "sslmode=disable" not in self._raw_url.lower()
        self._pool = await asyncpg.create_pool(
            dsn=self._dsn,
            min_size=1,
            max_size=5,
            timeout=15.0,
            max_inactive_connection_lifetime=240.0,
            ssl="require" if use_ssl else None,
        )
        async with self._pool.acquire() as conn:
            await conn.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id TEXT PRIMARY KEY,
                    email TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                );
                CREATE TABLE IF NOT EXISTS documents (
                    doc_id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    filename TEXT NOT NULL,
                    file_type TEXT NOT NULL,
                    file_size_bytes INTEGER NOT NULL,
                    sha256_hash TEXT NOT NULL,
                    chunk_count INTEGER NOT NULL,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    UNIQUE (user_id, sha256_hash)
                );
                CREATE INDEX IF NOT EXISTS idx_documents_user_id ON documents(user_id);
                """
            )

    async def close(self) -> None:
        if self._pool:
            await self._pool.close()

    async def health_check(self) -> str:
        if not self._pool:
            return "not_initialized"
        try:
            async with self._pool.acquire() as conn:
                await conn.fetchval("SELECT 1")
            return "ok"
        except Exception as exc:
            logger.warning("Postgres health check failed: %s", exc)
            return "unavailable"

    async def get_user_by_email(self, email: str) -> dict[str, Any] | None:
        assert self._pool is not None
        async with self._pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT id, email, password_hash, created_at FROM users WHERE email = $1",
                email.lower(),
            )
            return dict(row) if row else None

    async def create_user(self, email: str, password_hash: str) -> dict[str, Any]:
        assert self._pool is not None
        user_id = str(uuid.uuid4())
        async with self._pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                INSERT INTO users (id, email, password_hash)
                VALUES ($1, $2, $3)
                RETURNING id, email, created_at
                """,
                user_id,
                email.lower(),
                password_hash,
            )
            return dict(row)

    async def get_document_by_hash(self, user_id: str, sha256_hash: str) -> dict[str, Any] | None:
        assert self._pool is not None
        async with self._pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                SELECT doc_id, user_id, filename, file_type, file_size_bytes, sha256_hash, chunk_count,
                       to_char(created_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"') AS created_at
                FROM documents
                WHERE user_id = $1 AND sha256_hash = $2
                """,
                user_id,
                sha256_hash,
            )
            return dict(row) if row else None

    async def create_document(
        self,
        doc_id: str,
        user_id: str,
        filename: str,
        file_type: str,
        file_size_bytes: int,
        sha256_hash: str,
        chunk_count: int,
    ) -> dict[str, Any]:
        assert self._pool is not None
        async with self._pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                INSERT INTO documents (doc_id, user_id, filename, file_type, file_size_bytes, sha256_hash, chunk_count)
                VALUES ($1, $2, $3, $4, $5, $6, $7)
                RETURNING doc_id, user_id, filename, file_type, file_size_bytes, sha256_hash, chunk_count,
                          to_char(created_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"') AS created_at
                """,
                doc_id,
                user_id,
                filename,
                file_type,
                file_size_bytes,
                sha256_hash,
                chunk_count,
            )
            return dict(row)

    async def list_documents(self, user_id: str) -> list[dict[str, Any]]:
        assert self._pool is not None
        async with self._pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT doc_id, filename, file_type, file_size_bytes, chunk_count,
                       to_char(created_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"') AS created_at
                FROM documents
                WHERE user_id = $1
                ORDER BY created_at DESC
                """,
                user_id,
            )
            return [dict(r) for r in rows]

    async def get_document(self, user_id: str, doc_id: str) -> dict[str, Any] | None:
        assert self._pool is not None
        async with self._pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                SELECT doc_id, filename, file_type, file_size_bytes, chunk_count,
                       to_char(created_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"Z"') AS created_at
                FROM documents
                WHERE user_id = $1 AND doc_id = $2
                """,
                user_id,
                doc_id,
            )
            return dict(row) if row else None

    async def delete_document(self, user_id: str, doc_id: str) -> bool:
        assert self._pool is not None
        async with self._pool.acquire() as conn:
            result = await conn.execute(
                "DELETE FROM documents WHERE user_id = $1 AND doc_id = $2",
                user_id,
                doc_id,
            )
            return result.endswith("1")


class InMemoryStore:
    """Simple in-memory repository used for automated pytest tests and offline demos."""

    def __init__(self) -> None:
        self.users: dict[str, dict[str, Any]] = {}
        self.documents: dict[str, dict[str, Any]] = {}

    async def init(self) -> None:
        return None

    async def close(self) -> None:
        return None

    async def health_check(self) -> str:
        return "ok (in-memory)"

    async def get_user_by_email(self, email: str) -> dict[str, Any] | None:
        return self.users.get(email.lower())

    async def create_user(self, email: str, password_hash: str) -> dict[str, Any]:
        user = {
            "id": str(uuid.uuid4()),
            "email": email.lower(),
            "password_hash": password_hash,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        self.users[email.lower()] = user
        return user

    async def get_document_by_hash(self, user_id: str, sha256_hash: str) -> dict[str, Any] | None:
        for doc in self.documents.values():
            if doc["user_id"] == user_id and doc["sha256_hash"] == sha256_hash:
                return doc
        return None

    async def create_document(
        self,
        doc_id: str,
        user_id: str,
        filename: str,
        file_type: str,
        file_size_bytes: int,
        sha256_hash: str,
        chunk_count: int,
    ) -> dict[str, Any]:
        doc = {
            "doc_id": doc_id,
            "user_id": user_id,
            "filename": filename,
            "file_type": file_type,
            "file_size_bytes": file_size_bytes,
            "sha256_hash": sha256_hash,
            "chunk_count": chunk_count,
            "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        self.documents[doc_id] = doc
        return doc

    async def list_documents(self, user_id: str) -> list[dict[str, Any]]:
        docs = [d for d in self.documents.values() if d["user_id"] == user_id]
        return sorted(docs, key=lambda d: d["created_at"], reverse=True)

    async def get_document(self, user_id: str, doc_id: str) -> dict[str, Any] | None:
        doc = self.documents.get(doc_id)
        if doc and doc["user_id"] == user_id:
            return doc
        return None

    async def delete_document(self, user_id: str, doc_id: str) -> bool:
        doc = self.documents.get(doc_id)
        if doc and doc["user_id"] == user_id:
            del self.documents[doc_id]
            return True
        return False
