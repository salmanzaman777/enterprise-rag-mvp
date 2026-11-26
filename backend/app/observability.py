"""Observability module: Langfuse Cloud tracing + rolling p50/p95 & token metrics."""

from collections import deque
from contextlib import ExitStack, contextmanager
import logging
from typing import Any, Iterator

from app.config import Settings

logger = logging.getLogger("rag.observability")


class MetricsCollector:
    """In-memory rolling window tracker for latency percentiles, tokens, and errors."""

    def __init__(self, max_samples: int = 500) -> None:
        self._latencies_ms: deque[float] = deque(maxlen=max_samples)
        self.total_requests: int = 0
        self.error_count: int = 0
        self.total_input_tokens: int = 0
        self.total_output_tokens: int = 0

    def record_request(
        self,
        latency_ms: float,
        is_error: bool = False,
        input_tokens: int = 0,
        output_tokens: int = 0,
    ) -> None:
        """Record one API request's latency, status, and token consumption."""
        self.total_requests += 1
        if is_error:
            self.error_count += 1
        self._latencies_ms.append(latency_ms)
        self.total_input_tokens += max(0, input_tokens)
        self.total_output_tokens += max(0, output_tokens)

    def _percentile(self, pct: float) -> float:
        if not self._latencies_ms:
            return 0.0
        ordered = sorted(self._latencies_ms)
        idx = int(round((pct / 100.0) * (len(ordered) - 1)))
        return round(ordered[idx], 2)

    def snapshot(self) -> dict[str, Any]:
        """Return current p50/p95 latencies, error rate, and token totals."""
        error_rate = round(self.error_count / self.total_requests, 4) if self.total_requests else 0.0
        return {
            "total_requests": self.total_requests,
            "error_count": self.error_count,
            "error_rate": error_rate,
            "latency_p50_ms": self._percentile(50),
            "latency_p95_ms": self._percentile(95),
            "total_input_tokens": self.total_input_tokens,
            "total_output_tokens": self.total_output_tokens,
            "estimated_cost_usd": 0.0,  # 100% free-tier stack
        }


metrics_collector = MetricsCollector()


class Tracer:
    """Safe wrapper around Langfuse Cloud SDK that degrades to a no-op if unconfigured."""

    def __init__(self, settings: Settings) -> None:
        self._client: Any = None
        if settings.langfuse_public_key and settings.langfuse_secret_key:
            try:
                from langfuse import Langfuse

                self._client = Langfuse(
                    public_key=settings.langfuse_public_key,
                    secret_key=settings.langfuse_secret_key,
                    host=settings.langfuse_host,
                )
            except Exception as exc:
                logger.warning("Langfuse initialization skipped: %s", exc)

    @property
    def enabled(self) -> bool:
        return self._client is not None

    @contextmanager
    def span(self, name: str, metadata: dict[str, Any] | None = None) -> Iterator[Any]:
        """Create a Langfuse span if enabled, otherwise yield a lightweight dummy object."""
        if not self._client:
            yield None
            return

        # Support both Langfuse v3+ (start_as_current_observation) and v2 (trace)
        # without swallowing or double-yielding on caller exceptions.
        with ExitStack() as stack:
            obs: Any = None
            try:
                if hasattr(self._client, "start_as_current_observation"):
                    obs = stack.enter_context(
                        self._client.start_as_current_observation(
                            as_type="span", name=name, input=metadata
                        )
                    )
                else:
                    obs = self._client.trace(name=name, metadata=metadata or {})
            except Exception as exc:
                logger.debug("Langfuse span error (%s): %s", name, exc)
                obs = None
            yield obs

    def flush(self) -> None:
        """Flush buffered events without crashing the request lifecycle."""
        if self._client:
            try:
                self._client.flush()
            except Exception:
                pass
