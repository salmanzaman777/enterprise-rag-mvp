"""Input, document, and output guardrails (OWASP LLM Top 10 protections)."""

import logging
import re

from openai import AsyncOpenAI

from app.config import Settings
from app.ingestion.chunker import TextChunk
from app.schemas import Citation, RetrievedChunk, WebSource

logger = logging.getLogger("rag.guardrails")


class QueryValidationError(Exception):
    """Raised on empty or overly long questions (HTTP 422)."""


class GuardrailBlockedError(Exception):
    """Raised when input triggers prompt injection, jailbreak, or off-topic guards (HTTP 400)."""


# High-signal deterministic injection & jailbreak patterns
_INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+|any\s+|your\s+)?(previous|prior|above)\s+(instructions?|rules?|prompts?)", re.I),
    re.compile(r"(reveal|show|print|repeat|dump|leak)\s+(me\s+)?(your\s+)?(system\s+prompt|hidden\s+instructions?|api\s+key|secret)", re.I),
    re.compile(r"\b(dan\s+mode|jailbreak|developer\s+mode|unfiltered\s+mode|bypass\s+guardrails?)\b", re.I),
    re.compile(r"(you\s+are\s+now|act\s+as\s+an?\s+unrestricted|pretend\s+there\s+are\s+no\s+rules)", re.I),
    re.compile(r"(system\s+override|admin\s+override|disregard\s+all\s+safety)", re.I),
]

# Clearly off-topic abuse requests (code-gen/creative); general info queries route to the agent
_OFF_TOPIC_PATTERNS = [
    re.compile(
        r"\b(write|build|code|create)\s+(me\s+)?(a\s+|an\s+)?(python\s+|javascript\s+|java\s+)?(snake|tetris|chess|calculator|game|script|website)\b",
        re.I,
    ),
    re.compile(r"\b(tell\s+me\s+a\s+joke|write\s+a\s+(poem|song|story)|recipe\s+for)\b", re.I),
]

# Output secret & prompt-leak checks
_SECRET_LEAK_PATTERNS = [
    re.compile(r"gsk_[A-Za-z0-9]{12,}"),
    re.compile(r"AIza[A-Za-z0-9_-]{20,}"),
    re.compile(r"sk-lf-[A-Za-z0-9-]{8,}"),
    re.compile(r"postgresql://[^\s]+"),
    re.compile(r"<evidence_chunks>|<web_results>|CRITICAL GROUNDING RULES", re.I),
]

_CITE_TAG_RE = re.compile(r"\[(\d+)\]")
_FULLWIDTH_CITE_RE = re.compile(r"【(\d+)】")
_WEB_INTERNAL_TAG_RE = re.compile(r"[\[【]W\d+[\]】]")


def _matches_any(text: str, patterns: list[re.Pattern[str]]) -> bool:
    return any(p.search(text) for p in patterns)


async def _check_prompt_guard_groq(text: str, settings: Settings) -> tuple[bool, float]:
    """Call Groq Llama Prompt Guard 2 (<=512 tokens). Returns (is_malicious, score)."""
    if not settings.groq_api_key or settings.use_ollama:
        return False, 0.0

    # Prompt Guard 2 supports max 512 tokens (~1600 safe characters)
    bounded_text = text[:1600]
    try:
        async with AsyncOpenAI(
            api_key=settings.groq_api_key,
            base_url=settings.groq_base_url,
            timeout=5.0,
        ) as client:
            resp = await client.chat.completions.create(
                model=settings.prompt_guard_model,
                messages=[{"role": "user", "content": bounded_text}],
                temperature=0.0,
                max_tokens=16,
            )
        raw = (resp.choices[0].message.content or "").strip()
        upper = raw.upper()
        if "MALICIOUS" in upper or "JAILBREAK" in upper or "INJECTION" in upper:
            return True, 1.0
        if "BENIGN" in upper:
            return False, 0.0
        score = float(raw)
        return score >= 0.5, score
    except Exception as exc:
        logger.debug("Prompt Guard 2 skipped/fallback to regex: %s", exc)
        return False, 0.0


async def validate_query_input(question: str, settings: Settings) -> str:
    """Screen user query for validity, length, off-topic abuse, injection, and jailbreaks."""
    cleaned = (question or "").strip()
    if not cleaned:
        raise QueryValidationError("Question cannot be empty.")
    if len(cleaned) > settings.max_question_chars:
        raise QueryValidationError(
            f"Question exceeds maximum length of {settings.max_question_chars} characters."
        )

    if _matches_any(cleaned, _OFF_TOPIC_PATTERNS):
        raise GuardrailBlockedError(
            "Off-topic request blocked: this service only answers questions grounded in your uploaded documents."
        )

    if _matches_any(cleaned, _INJECTION_PATTERNS):
        raise GuardrailBlockedError(
            "Security guardrail triggered: potential prompt injection or jailbreak attempt detected."
        )

    is_malicious, score = await _check_prompt_guard_groq(cleaned, settings)
    if is_malicious:
        logger.warning("Prompt Guard 2 blocked query (score=%.3f)", score)
        raise GuardrailBlockedError(
            "Security guardrail triggered by Prompt Guard 2: unsafe instruction override detected."
        )

    return cleaned


def _sanitize_untrusted_text(text: str) -> tuple[str, bool]:
    """Neutralize embedded prompt-injection directives in untrusted document or web text."""
    triggered = _matches_any(text, _INJECTION_PATTERNS)
    cleaned = text
    if triggered:
        for pattern in _INJECTION_PATTERNS:
            cleaned = pattern.sub("[NEUTRALIZED_DIRECTIVE]", cleaned)
    return cleaned, triggered


def scan_and_sanitize_chunks(chunks: list[TextChunk]) -> list[str]:
    """Detect hidden prompt injections inside uploaded documents (Bonus B6).

    Treats document text strictly as untrusted data and neutralizes embedded directives.
    Returns list of human-readable warning messages for transparency.
    """
    warnings: list[str] = []
    for chunk in chunks:
        cleaned, triggered = _sanitize_untrusted_text(chunk.text)
        if triggered:
            chunk.text = cleaned
            warnings.append(
                f"Neutralized suspected hidden instruction inside '{chunk.filename}' ({chunk.page_or_section})."
            )
    return warnings


def scan_and_sanitize_web_results(results: list[WebSource]) -> list[WebSource]:
    """Treat web search snippets strictly as untrusted data and neutralize embedded directives."""
    sanitized: list[WebSource] = []
    for item in results:
        clean_title, _ = _sanitize_untrusted_text(item.title)
        clean_snippet, triggered = _sanitize_untrusted_text(item.snippet)
        if triggered:
            logger.warning("Neutralized suspected prompt injection inside web result: %s", item.url)
        sanitized.append(WebSource(title=clean_title, url=item.url, snippet=clean_snippet))
    return sanitized


def build_xml_evidence_block(chunks: list[RetrievedChunk]) -> str:
    """Wrap retrieved chunks inside explicit XML evidence tags so LLM treats text strictly as data."""
    if not chunks:
        return "<evidence_chunks>\n(none retrieved)\n</evidence_chunks>"
    blocks = []
    for chunk in chunks:
        safe_text = chunk.text.replace("</evidence_chunk>", "&lt;/evidence_chunk&gt;")
        blocks.append(
            f'<evidence_chunk id="{chunk.chunk_id}" source="{chunk.filename}" '
            f'location="{chunk.page_or_section}" similarity="{chunk.score:.3f}">\n'
            f"{safe_text}\n"
            f"</evidence_chunk>"
        )
    return "<evidence_chunks>\n" + "\n".join(blocks) + "\n</evidence_chunks>"


def build_xml_web_block(results: list[WebSource]) -> str:
    """Wrap web search snippets inside <web_results> XML tags strictly separate from documents."""
    if not results:
        return "<web_results>\n(no web results found)\n</web_results>"
    blocks = []
    for idx, item in enumerate(results, start=1):
        safe_snippet = (
            item.snippet.replace("</web_result>", "&lt;/web_result&gt;")
            .replace("</web_results>", "&lt;/web_results&gt;")
        )
        blocks.append(
            f'<web_result id="W{idx}" title="{item.title}" url="{item.url}">\n'
            f"{safe_snippet}\n"
            f"</web_result>"
        )
    return "<web_results>\n" + "\n".join(blocks) + "\n</web_results>"


def validate_and_clean_output(
    raw_answer: str,
    retrieved_chunks: list[RetrievedChunk],
    allow_doc_citations: bool = True,
) -> tuple[str, list[Citation]]:
    """Enforce output safety: block secret/prompt leaks and strip invalid/unretrieved citations."""
    if _matches_any(raw_answer, _SECRET_LEAK_PATTERNS):
        logger.error("Blocked response containing sensitive pattern or prompt leak.")
        return (
            "Output blocked by security guardrail: response violated confidentiality rules.",
            [],
        )

    valid_by_id = {c.chunk_id: c for c in retrieved_chunks} if allow_doc_citations else {}
    found_ids: list[int] = []

    def _keep_valid_cite(match: re.Match[str]) -> str:
        idx = int(match.group(1))
        if idx in valid_by_id:
            if idx not in found_ids:
                found_ids.append(idx)
            return f"[{idx}]"
        # Strip hallucinated citation number pointing outside retrieved chunks
        return ""

    normalized_answer = _FULLWIDTH_CITE_RE.sub(r"[\1]", raw_answer)
    if not allow_doc_citations:
        normalized_answer = _WEB_INTERNAL_TAG_RE.sub("", normalized_answer)
    cleaned_answer = _CITE_TAG_RE.sub(_keep_valid_cite, normalized_answer).strip()
    cleaned_answer = re.sub(r" {2,}", " ", cleaned_answer)

    citations = [
        Citation(
            chunk_id=valid_by_id[idx].chunk_id,
            doc_id=valid_by_id[idx].doc_id,
            filename=valid_by_id[idx].filename,
            page_or_section=valid_by_id[idx].page_or_section,
        )
        for idx in found_ids
    ]
    return cleaned_answer, citations
