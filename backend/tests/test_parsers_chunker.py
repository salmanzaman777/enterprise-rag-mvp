"""Unit tests for multi-format parsers and Config A vs Config B chunking."""

from pathlib import Path
import pytest

from app.config import get_settings
from app.ingestion.chunker import chunk_fixed_baseline, chunk_structure_aware
from app.ingestion.parsers import (
    BadDocumentError,
    UnsupportedFileTypeError,
    compute_sha256,
    parse_document,
)

CORPUS_DIR = Path(__file__).resolve().parent.parent / "evals" / "corpus"
FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"


@pytest.mark.parametrize(
    ("filename", "expected_type", "expected_snippet"),
    [
        ("01_NovaCloud_HR_Leave_Benefits_Policy.pdf", "pdf", "22 paid vacation days"),
        ("02_NovaCloud_Support_Escalation_SOP.docx", "docx", "VP of Engineering"),
        ("03_NovaCloud_Product_Pricing_Overview.pptx", "pptx", "15% annual discount"),
        ("04_NovaCloud_Incident_Runbook.md", "md", "helm rollback novacloud-api 0"),
        ("05_NovaCloud_Customer_FAQ_and_Addendum.txt", "txt", "$75 per day"),
    ],
)
def test_parse_all_five_formats(filename: str, expected_type: str, expected_snippet: str) -> None:
    """Verify PDF, DOCX (with tables), PPTX (with notes), MD, and TXT all extract accurately."""
    settings = get_settings()
    raw = (CORPUS_DIR / filename).read_bytes()
    file_type, sections = parse_document(
        filename=filename,
        raw_bytes=raw,
        allowed_extensions=settings.allowed_extensions,
        max_file_size_bytes=settings.max_file_size_bytes,
        max_pdf_pages=settings.max_pdf_pages,
        min_chars_per_pdf_page=settings.min_chars_per_pdf_page,
    )
    assert file_type == expected_type
    assert len(sections) >= 1
    combined = "\n".join(s.text for s in sections)
    assert expected_snippet in combined


def test_reject_unsupported_file_type() -> None:
    settings = get_settings()
    raw = (FIXTURES_DIR / "unsupported.csv").read_bytes()
    with pytest.raises(UnsupportedFileTypeError):
        parse_document(
            "unsupported.csv",
            raw,
            settings.allowed_extensions,
            settings.max_file_size_bytes,
            settings.max_pdf_pages,
            settings.min_chars_per_pdf_page,
        )


def test_reject_scanned_and_corrupt_pdfs() -> None:
    settings = get_settings()
    for fname in ("scanned_empty.pdf", "corrupt_broken.pdf"):
        raw = (FIXTURES_DIR / fname).read_bytes()
        with pytest.raises(BadDocumentError):
            parse_document(
                fname,
                raw,
                settings.allowed_extensions,
                settings.max_file_size_bytes,
                settings.max_pdf_pages,
                settings.min_chars_per_pdf_page,
            )


def test_reject_empty_and_oversized_files() -> None:
    settings = get_settings()
    with pytest.raises(BadDocumentError):
        parse_document("empty.txt", b"", settings.allowed_extensions, 1024, 50, 50)
    with pytest.raises(BadDocumentError):
        parse_document("huge.txt", b"a" * 2048, settings.allowed_extensions, 1024, 50, 50)


def test_chunk_metadata_and_header_enrichment() -> None:
    settings = get_settings()
    path = CORPUS_DIR / "02_NovaCloud_Support_Escalation_SOP.docx"
    raw = path.read_bytes()
    _, sections = parse_document(
        path.name,
        raw,
        settings.allowed_extensions,
        settings.max_file_size_bytes,
        settings.max_pdf_pages,
        settings.min_chars_per_pdf_page,
    )
    sha = compute_sha256(raw)
    cfg_a = chunk_fixed_baseline(sections, "doc-1", "user-1", path.name, sha)
    cfg_b = chunk_structure_aware(sections, "doc-1", "user-1", path.name, sha)

    assert len(cfg_a) >= 1
    assert len(cfg_b) >= 1
    for pos, chunk in enumerate(cfg_b):
        assert chunk.doc_id == "doc-1"
        assert chunk.user_id == "user-1"
        assert chunk.filename == path.name
        assert chunk.chunk_position == pos
        assert chunk.sha256_hash == sha
        assert chunk.text.startswith("[Document: 02_NovaCloud_Support_Escalation_SOP.docx |")
