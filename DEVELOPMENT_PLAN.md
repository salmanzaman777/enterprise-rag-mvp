# Zero-Cost Production RAG Service — Revised Development Plan (v2)

This document updates and locks down the engineering specifications from
`Assignment_5_Portfolio_Project_1_Enterprise_RAG_Plan.pdf` so the MVP runs
flawlessly under Render's 512 MB RAM cap, passes all 15 Mandatory + 8 Bonus
rubric criteria (128/128), and stays clean and easy to read for learners.

## Key Engineering Revisions Over v1 Blueprint

1. **Split Runtime vs. Dev/Eval Dependencies (RAM Safety):**
   - `backend/requirements.txt` contains ONLY production API packages (no `ragas`/`jupyter`/`pytest` on Render) to keep container memory safely `<220 MB`.
   - `backend/requirements-dev.txt` contains `pytest`, `ragas`, and `jupyter` for local evaluation and CI.

2. **Exact Postgres DDL & Atomic Neon/Qdrant Sync:**
   - `users` (`id`, `email`, `password_hash`, `created_at`) and `documents` (`id`, `user_id`, `filename`, `file_type`, `file_size_bytes`, `sha256_hash`, `chunk_count`, `created_at`).
   - Duplicate check scoped strictly per `(user_id, sha256_hash)` to prevent cross-tenant file existence leakage.
   - Neon `asyncpg` pool handles SSL cleanly and automatically reconnects after Neon 5-min idle sleep.
   - Qdrant creates keyword payload indexes (`user_id`, `doc_id`) at startup.
   - Upload/delete uses compensating cleanup so Neon and Qdrant never go out of sync.

3. **Full Table-Aware Multi-Format Parsers & Pure-Python Chunker:**
   - PDF via `pymupdf4llm` / `fitz` (detects scanned PDFs `<50` chars/page -> `400`).
   - DOCX via `python-docx` iterating body children in document order so embedded Word tables convert cleanly to Markdown tables.
   - PPTX via `python-pptx` reading slide titles, shapes, tables, and speaker notes.
   - MD & TXT via strict UTF-8 validation.
   - Streaming 15 MB upload size check and 50-page PDF limit -> `400`.
   - Pure-Python chunker implementing both Config A (fixed 500-char baseline) and Config B (structure-aware H1-H3 + table-header-preserving 512-token splitter with 15% overlap).

4. **Prompt Guard 2 & Grounded Citation Contract:**
   - User queries screened by deterministic rules + Groq `meta-llama/llama-prompt-guard-2-86m` (truncated safely to <=512 tokens, with fallback to deterministic checks if Groq is unreachable).
   - Document chunks scanned for injection patterns on upload and strictly XML-fenced (`<evidence_chunk id="1" ...>`) in prompts.
   - Citations standardized strictly as `[1]`, `[2]` matching `retrieved_chunks` indices, verified by an output regex validator that strips unretrieved cites and blocks secret/prompt leaks.
   - Zero-chunk short-circuit: when Qdrant returns 0 chunks >= 0.35 similarity, skip LLM and return an instant deterministic refusal (`HTTP 200`).

5. **Two-Mode Testing & Reproducible Evaluation:**
   - `tests/` runs 100% offline/fast via clean in-memory dependency overrides (`pytest`) AND supports live integration verification.
   - `evals/run_eval.py` evaluates our 5-doc NovaCloud corpus + 35-Q Golden Set (12 Direct/Tables, 8 Reworded/Multi, 6 Unanswerable, 5 Multilingual Urdu/Arabic, 4 Adversarial) across Config A vs Config B and writes `docs/EVAL.md`.
