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
            "Search the public web for up-to-date, latest, or external information when "
            "enterprise documents do not contain enough information. Include the current year "
            "for time-sensitive queries, and optionally set topic='news' or time_range for fresh info."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Specific, well-targeted web search query.",
                },
                "topic": {
                    "type": "string",
                    "enum": ["general", "news", "finance"],
                    "description": "Optional search domain: 'news' for current events, 'finance' for markets, 'general' otherwise.",
                },
                "time_range": {
                    "type": "string",
                    "enum": ["day", "week", "month", "year"],
                    "description": "Optional recency filter for latest updates; omit for evergreen or live pricing queries.",
                },
            },
            "required": ["query"],
        },
    },
}


async def search_web(
    query: str,
    settings: Settings,
    topic: str = "general",
    time_range: str | None = None,
) -> tuple[list[WebSource], int]:
    """Execute a Tavily search query and return (sources, latency_ms)."""
    cleaned_query = (query or "").strip()
    if not cleaned_query or not settings.tavily_api_key:
        if not settings.tavily_api_key:
            logger.warning("TAVILY_API_KEY is not configured; returning empty web results.")
        return [], 0

    payload: dict = {
        "api_key": settings.tavily_api_key,
        "query": cleaned_query,
        "topic": topic if topic in {"general", "news", "finance"} else "general",
        "search_depth": "advanced",
        "max_results": settings.web_search_max_results,
        "include_answer": False,
    }
    if time_range in {"day", "week", "month", "year"}:
        payload["time_range"] = time_range

    start = time.perf_counter()
    try:
        async with httpx.AsyncClient(timeout=settings.web_search_timeout_seconds) as client:
            resp = await client.post(TAVILY_SEARCH_URL, json=payload)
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
        pub = str(item.get("published_date", "") or "").strip()
        raw_content = str(item.get("content", "")).strip()[:550]
        snippet = f"[{pub}] {raw_content}" if pub else raw_content
        sources.append(WebSource(title=title, url=url, snippet=snippet))

    return sources, latency_ms
