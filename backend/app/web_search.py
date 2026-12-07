"""Tavily web search tool definition and async HTTP client (zero extra dependencies)."""

import logging
import time

import httpx

from app.config import Settings
from app.schemas import WebSource

logger = logging.getLogger("rag.web_search")

TAVILY_SEARCH_URL = "https://api.tavily.com/search"

WEB_SEARCH_TOOL: dict = {
    "type": "function",
    "function": {
        "name": "web_search",
        "description": (
            "Search the public web for up-to-date or external information ONLY when the "
            "retrieved enterprise documents do not contain enough information to answer the question."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Concise, specific web search query.",
                }
            },
            "required": ["query"],
        },
    },
}


async def search_web(query: str, settings: Settings) -> tuple[list[WebSource], int]:
    """Execute a Tavily search query and return (sources, latency_ms)."""
    cleaned_query = (query or "").strip()
    if not cleaned_query or not settings.tavily_api_key:
        if not settings.tavily_api_key:
            logger.warning("TAVILY_API_KEY is not configured; returning empty web results.")
        return [], 0

    start = time.perf_counter()
    try:
        async with httpx.AsyncClient(timeout=settings.web_search_timeout_seconds) as client:
            resp = await client.post(
                TAVILY_SEARCH_URL,
                json={
                    "api_key": settings.tavily_api_key,
                    "query": cleaned_query,
                    "max_results": settings.web_search_max_results,
                    "search_depth": "basic",
                    "include_answer": False,
                },
            )
            resp.raise_for_status()
            data = resp.json()
    except Exception as exc:
        latency_ms = int((time.perf_counter() - start) * 1000)
        logger.warning("Tavily web search failed: %s", exc)
        return [], latency_ms

    latency_ms = int((time.perf_counter() - start) * 1000)
    sources: list[WebSource] = []
    for item in data.get("results", [])[: settings.web_search_max_results]:
        url = str(item.get("url", "")).strip()
        if not url:
            continue
        title = str(item.get("title", "")).strip() or url
        snippet = str(item.get("content", "")).strip()[:500]
        sources.append(WebSource(title=title, url=url, snippet=snippet))

    return sources, latency_ms
