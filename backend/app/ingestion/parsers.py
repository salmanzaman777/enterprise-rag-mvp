"""Multi-format document parsers for PDF, DOCX, PPTX, MD, and TXT."""

from dataclasses import dataclass
import hashlib
from io import BytesIO
from pathlib import Path

from docx import Document as DocxDocument
from docx.oxml.table import CT_Tbl
from docx.oxml.text.paragraph import CT_P
from docx.table import Table
from docx.text.paragraph import Paragraph
import pymupdf
from pptx import Presentation

try:
    import pymupdf4llm
except ImportError:  # Graceful fallback if pymupdf4llm is absent in minimal test envs
    pymupdf4llm = None


class UnsupportedFileTypeError(Exception):
    """Raised when uploaded file extension is not allowed (HTTP 415)."""


class BadDocumentError(Exception):
    """Raised when file is empty, scanned, corrupt, or exceeds caps (HTTP 400)."""


@dataclass
class SectionBlock:
    """Extracted text segment with source location provenance."""

    text: str
    page_or_section: str


def compute_sha256(raw_bytes: bytes) -> str:
    """Return hex SHA-256 digest used for per-user duplicate detection."""
    return hashlib.sha256(raw_bytes).hexdigest()


def _table_to_markdown(rows: list[list[str]]) -> str:
    """Convert a 2D list of table cell strings into a Markdown pipe table."""
    cleaned = [[cell.replace("\n", " ").strip() for cell in row] for row in rows if any(c.strip() for c in row)]
    if not cleaned:
        return ""
    col_count = max(len(r) for r in cleaned)
    normalized = [r + [""] * (col_count - len(r)) for r in cleaned]
    header = "| " + " | ".join(normalized[0]) + " |"
    separator = "| " + " | ".join(["---"] * col_count) + " |"
    body = ["| " + " | ".join(row) + " |" for row in normalized[1:]]
    return "\n".join([header, separator, *body])


def _parse_pdf(raw_bytes: bytes, max_pages: int, min_chars_per_page: int) -> list[SectionBlock]:
    """Extract Markdown text per page from PDF and reject scanned/empty PDFs."""
    try:
        doc = pymupdf.open(stream=raw_bytes, filetype="pdf")
    except Exception as exc:
        raise BadDocumentError(f"Corrupt or unreadable PDF file: {exc}") from exc

    try:
        if doc.page_count == 0:
            raise BadDocumentError("PDF contains zero pages.")
        if doc.page_count > max_pages:
            raise BadDocumentError(f"PDF exceeds maximum page limit ({max_pages} pages).")

        sections: list[SectionBlock] = []
        total_non_ws_chars = 0

        for page_idx in range(doc.page_count):
            raw_text = doc[page_idx].get_text("text") or ""
            total_non_ws_chars += len("".join(raw_text.split()))

            if pymupdf4llm is not None:
                md_text = pymupdf4llm.to_markdown(doc, pages=[page_idx], show_progress=False).strip()
            else:
                md_text = raw_text.strip()

            if md_text:
                sections.append(SectionBlock(text=md_text, page_or_section=f"Page {page_idx + 1}"))

        avg_chars = total_non_ws_chars / max(1, doc.page_count)
        if avg_chars < min_chars_per_page or not sections:
            raise BadDocumentError(
                "Scanned or image-only PDF detected (under 50 characters/page). Please upload a text-searchable PDF."
            )
        return sections
    finally:
        doc.close()


def _parse_docx(raw_bytes: bytes) -> list[SectionBlock]:
    """Extract paragraphs and tables in reading order from a DOCX file."""
    try:
        doc = DocxDocument(BytesIO(raw_bytes))
    except Exception as exc:
        raise BadDocumentError(f"Corrupt or unreadable DOCX file: {exc}") from exc

    sections: list[SectionBlock] = []
    current_section = "Section: Document Body"
    buffer: list[str] = []

    def flush_buffer() -> None:
        text = "\n\n".join(part for part in buffer if part.strip()).strip()
        if text:
            sections.append(SectionBlock(text=text, page_or_section=current_section))
        buffer.clear()

    for child in doc.element.body.iterchildren():
        if isinstance(child, CT_P):
            para = Paragraph(child, doc)
            text = para.text.strip()
            if not text:
                continue
            style_name = (para.style.name or "").lower() if para.style else ""
            if style_name.startswith("heading"):
                flush_buffer()
                level = 1 if "1" in style_name else (2 if "2" in style_name else 3)
                current_section = f"Section: {text}"
                buffer.append(f"{'#' * level} {text}")
            else:
                buffer.append(text)
        elif isinstance(child, CT_Tbl):
            table = Table(child, doc)
            rows = [[cell.text.strip() for cell in row.cells] for row in table.rows]
            md_table = _table_to_markdown(rows)
            if md_table:
                buffer.append(md_table)

    flush_buffer()
    if not sections:
        raise BadDocumentError("DOCX file contains no extractable text or tables.")
    return sections


def _parse_pptx(raw_bytes: bytes) -> list[SectionBlock]:
    """Extract slide titles, text shapes, tables, and speaker notes from PPTX."""
    try:
        prs = Presentation(BytesIO(raw_bytes))
    except Exception as exc:
        raise BadDocumentError(f"Corrupt or unreadable PPTX file: {exc}") from exc

    sections: list[SectionBlock] = []
    for idx, slide in enumerate(prs.slides, start=1):
        parts: list[str] = []
        title = ""
        if slide.shapes.title and slide.shapes.title.text:
            title = slide.shapes.title.text.strip()
            parts.append(f"# {title}")

        for shape in slide.shapes:
            if shape == slide.shapes.title:
                continue
            if shape.has_text_frame:
                txt = "\n".join(p.text.strip() for p in shape.text_frame.paragraphs if p.text.strip())
                if txt:
                    parts.append(txt)
            if shape.has_table:
                rows = [[cell.text.strip() for cell in row.cells] for row in shape.table.rows]
                md_table = _table_to_markdown(rows)
                if md_table:
                    parts.append(md_table)

        if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
            notes = slide.notes_slide.notes_text_frame.text.strip()
            if notes:
                parts.append(f"Speaker Notes: {notes}")

        combined = "\n\n".join(parts).strip()
        if combined:
            label = f"Slide {idx}: {title}" if title else f"Slide {idx}"
            sections.append(SectionBlock(text=combined, page_or_section=label))

    if not sections:
        raise BadDocumentError("PPTX file contains no extractable text or tables.")
    return sections


def _parse_text_or_md(raw_bytes: bytes, file_ext: str) -> list[SectionBlock]:
    """Decode UTF-8 Markdown or plain text files and preserve headings."""
    try:
        decoded = raw_bytes.decode("utf-8").strip()
    except UnicodeDecodeError as exc:
        raise BadDocumentError("File is not valid UTF-8 text.") from exc

    if not decoded:
        raise BadDocumentError("Uploaded text file is empty.")

    if file_ext == ".md":
        sections: list[SectionBlock] = []
        current_label = "Section: Overview"
        current_lines: list[str] = []
        for line in decoded.splitlines():
            if line.lstrip().startswith(("# ", "## ", "### ")):
                if current_lines and "\n".join(current_lines).strip():
                    sections.append(SectionBlock(text="\n".join(current_lines).strip(), page_or_section=current_label))
                    current_lines.clear()
                current_label = f"Section: {line.lstrip('#').strip()}"
            current_lines.append(line)
        if current_lines and "\n".join(current_lines).strip():
            sections.append(SectionBlock(text="\n".join(current_lines).strip(), page_or_section=current_label))
        return sections or [SectionBlock(text=decoded, page_or_section="Section: Full Document")]

    return [SectionBlock(text=decoded, page_or_section="Section: Full Document")]


def parse_document(
    filename: str,
    raw_bytes: bytes,
    allowed_extensions: tuple[str, ...],
    max_file_size_bytes: int,
    max_pdf_pages: int,
    min_chars_per_pdf_page: int,
) -> tuple[str, list[SectionBlock]]:
    """Validate and extract structured sections from an uploaded document.

    Returns (file_type, sections). Raises UnsupportedFileTypeError (415) or BadDocumentError (400).
    """
    ext = Path(filename or "").suffix.lower()
    if ext not in allowed_extensions:
        raise UnsupportedFileTypeError(
            f"Unsupported file type '{ext or 'unknown'}'. Allowed: {', '.join(allowed_extensions)}"
        )

    if not raw_bytes:
        raise BadDocumentError("Uploaded file is empty (0 bytes).")
    if len(raw_bytes) > max_file_size_bytes:
        limit_mb = max_file_size_bytes // (1024 * 1024)
        raise BadDocumentError(f"File exceeds maximum size limit ({limit_mb} MB).")

    if ext == ".pdf":
        return "pdf", _parse_pdf(raw_bytes, max_pages=max_pdf_pages, min_chars_per_page=min_chars_per_pdf_page)
    if ext == ".docx":
        return "docx", _parse_docx(raw_bytes)
    if ext == ".pptx":
        return "pptx", _parse_pptx(raw_bytes)
    return ext.lstrip("."), _parse_text_or_md(raw_bytes, ext)
