"""Pure-Python chunking strategies (Config A fixed baseline & Config B structure-aware)."""

from dataclasses import dataclass
import re

from app.ingestion.parsers import SectionBlock


@dataclass
class TextChunk:
    """Chunk ready for embedding and vector storage with full provenance metadata."""

    doc_id: str
    user_id: str
    filename: str
    page_or_section: str
    chunk_position: int
    sha256_hash: str
    text: str


def estimate_tokens(text: str) -> int:
    """Fast, dependency-free token approximation (~4 chars per token)."""
    return max(1, len(text) // 4)


def chunk_fixed_baseline(
    sections: list[SectionBlock],
    doc_id: str,
    user_id: str,
    filename: str,
    sha256_hash: str,
    chunk_chars: int = 500,
    overlap_chars: int = 75,
) -> list[TextChunk]:
    """Config A (Baseline): Naive fixed 500-character sliding window."""
    combined = "\n\n".join(s.text for s in sections).strip()
    if not combined:
        return []

    step = max(1, chunk_chars - overlap_chars)
    chunks: list[TextChunk] = []
    pos = 0
    for start in range(0, len(combined), step):
        piece = combined[start : start + chunk_chars].strip()
        if not piece:
            continue
        chunks.append(
            TextChunk(
                doc_id=doc_id,
                user_id=user_id,
                filename=filename,
                page_or_section="Fixed Window",
                chunk_position=pos,
                sha256_hash=sha256_hash,
                text=piece,
            )
        )
        pos += 1
        if start + chunk_chars >= len(combined):
            break
    return chunks


def _split_large_table(table_text: str, max_chars: int) -> list[str]:
    """Split oversized Markdown tables by row while repeating the header row."""
    lines = [ln for ln in table_text.splitlines() if ln.strip()]
    if len(lines) <= 3 or len(table_text) <= max_chars:
        return [table_text]

    header = "\n".join(lines[:2])
    pieces: list[str] = []
    current = [header]
    for row in lines[2:]:
        candidate = "\n".join([*current, row])
        if len(candidate) > max_chars and len(current) > 1:
            pieces.append("\n".join(current))
            current = [header, row]
        else:
            current.append(row)
    if len(current) > 1 or len(pieces) == 0:
        pieces.append("\n".join(current))
    return pieces


def _split_blocks_preserving_tables(text: str, max_chars: int, overlap_chars: int) -> list[str]:
    """Split a section into blocks while keeping Markdown tables intact."""
    # Separate markdown tables from regular paragraphs
    paragraphs = re.split(r"\n{2,}", text.strip())
    units: list[str] = []
    for para in paragraphs:
        para = para.strip()
        if not para:
            continue
        if para.startswith("|") and "\n|" in para:
            units.extend(_split_large_table(para, max_chars))
        elif len(para) <= max_chars:
            units.append(para)
        else:
            # Recursive sentence/word split with overlap for oversized prose paragraphs
            step = max(1, max_chars - overlap_chars)
            for idx in range(0, len(para), step):
                part = para[idx : idx + max_chars].strip()
                if part:
                    units.append(part)
                if idx + max_chars >= len(para):
                    break

    merged: list[str] = []
    current = ""
    for unit in units:
        candidate = f"{current}\n\n{unit}".strip() if current else unit
        if len(candidate) <= max_chars:
            current = candidate
        else:
            if current:
                merged.append(current)
                tail = current[-overlap_chars:].strip() if overlap_chars > 0 and not current.startswith("|") else ""
                current = f"{tail}\n\n{unit}".strip() if tail and len(f"{tail}\n\n{unit}") <= max_chars else unit
            else:
                merged.append(unit)
                current = ""
    if current:
        merged.append(current)
    return merged


def chunk_structure_aware(
    sections: list[SectionBlock],
    doc_id: str,
    user_id: str,
    filename: str,
    sha256_hash: str,
    max_tokens: int = 512,
    overlap_ratio: float = 0.15,
) -> list[TextChunk]:
    """Config B (Production): Structure-aware H1-H3 + table-preserving splitter.

    Prepends document filename and section/page header to improve MRR.
    """
    max_chars = max_tokens * 4
    overlap_chars = int(max_chars * overlap_ratio)
    chunks: list[TextChunk] = []
    pos = 0

    for section in sections:
        header_prefix = f"[Document: {filename} | {section.page_or_section}]\n"
        budget = max(200, max_chars - len(header_prefix))
        pieces = _split_blocks_preserving_tables(section.text, max_chars=budget, overlap_chars=overlap_chars)
        for piece in pieces:
            chunks.append(
                TextChunk(
                    doc_id=doc_id,
                    user_id=user_id,
                    filename=filename,
                    page_or_section=section.page_or_section,
                    chunk_position=pos,
                    sha256_hash=sha256_hash,
                    text=f"{header_prefix}{piece}",
                )
            )
            pos += 1
    return chunks
