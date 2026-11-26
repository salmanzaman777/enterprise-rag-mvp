# Architecture & Design Decisions (`DESIGN.md`)

This system is 100% code-based (FastAPI + React + pure-Python RAG layers), uses zero no-code RAG auto-builders, and operates within a strict **$0.00/month** cloud budget and Render's **512 MB RAM** limit.

Every architectural choice balances four weighted criteria:
- **Answer Quality (35%)**
- **$0 Free-Tier Reliability (30%)**
- **Latency & <512 MB RAM Fit (20%)**
- **Production Portability (15%)**

---

## 1. Eight Core Architectural Decisions

### Decision 1: Evaluation & Demo Corpus
- **Chosen:** 5-Document Multi-Format Enterprise Corpus (`01_NovaCloud_HR_Leave_Benefits_Policy.pdf`, `02_NovaCloud_Support_Escalation_SOP.docx`, `03_NovaCloud_Product_Pricing_Overview.pptx`, `04_NovaCloud_Incident_Runbook.md`, `05_NovaCloud_Customer_FAQ_and_Addendum.txt`).
- **Why:** Tests multi-page PDF tables, embedded Word tables, PowerPoint pricing grids + speaker notes, Markdown headers/commands, UTF-8 currency symbols (`€`, `£`), and an intentional 2025 vs. 2026 travel meal policy contradiction.
- **Rejected:** Single-format toy `.txt` files (fails to stress table parsing or cross-document contradictions).
- **Trade-off:** Higher parser engineering effort upfront, yielding realistic enterprise validation.

### Decision 2: Text Extraction
- **Chosen:** `PyMuPDF4LLM` + `PyMuPDF`, `python-docx` (walking XML body children in order so Word tables become Markdown pipe tables), `python-pptx` (shapes, tables, and speaker notes), and strict UTF-8 decoding.
- **Why:** Fast CPU execution (~0.6s startup) and low memory (~220 MB steady state), cleanly fitting Render's 512 MB limit while detecting scanned/image-only PDFs (`<50` chars/page -> `400 Bad Request`).
- **Rejected:** IBM Docling (~1.9 GB PyTorch footprint causes instant Render OOM), `PyPDF2` (breaks multi-column tables), and paid third-party SaaS parsers (LlamaParse).
- **Trade-off:** Scanned OCR PDFs are rejected cleanly instead of OCR'd; Phase-2 Cloud Run deployment can swap in MIT Docling if OCR is required.

### Decision 3: Chunking Strategy
- **Chosen:** **Config B — Structure-Aware Markdown + Table-Preserving Splitter** (`512 tokens`, `15%` overlap, prepending `[Document: filename | section/page]` to each chunk).
- **Why:** Splits on `H1–H3` boundaries, preserves Markdown tables (repeating table headers if an oversized table must split), and empirically outperforms Config A (fixed 500-char baseline) in `EVAL.md` on Hit@5 and MRR.
- **Rejected:** Naive fixed-size slicing (severs table rows mid-fact), LLM/Semantic chunking (excessive ingest latency and free API quota exhaustion), and full-document stuffing (exceeds Groq's 8K TPM cap).
- **Trade-off:** ~15% extra token overlap storage, repaid by sharper table retrieval and top-2 ranking.

### Decision 4: Embedding Model
- **Chosen:** Google `gemini-embedding-001` via API with **768-dim Matryoshka (MRL)** truncation + L2 normalization + `task_type` (`RETRIEVAL_DOCUMENT` / `RETRIEVAL_QUERY`).
- **Why:** Top-tier multilingual MTEB performance (supporting Urdu and Arabic queries over English docs for Bonus B2), 2,048-token input limit, $0 free API, and **0 MB local RAM**.
- **Rejected:** Local `BGE-Large` / `E5` PyTorch models (>1.5 GB RAM triggers Render OOM), OpenAI/Cohere paid APIs, and `all-MiniLM-L6-v2` (weak non-English retrieval).
- **Trade-off:** External network hop (~200 ms) traded for 0 MB RAM footprint and strong multilingual accuracy.

### Decision 5: Vector Database
- **Chosen:** **Qdrant Cloud Free Tier** (1 GB RAM, 4 GB disk, HNSW Cosine, REST HTTPS) + **Neon Serverless Postgres** (1 GB permanent relational store for users and SHA-256 registry).
- **Why:** Persistent storage independent of Render's ephemeral disk, native `user_id`/`doc_id` payload indexing for multi-tenant isolation, instant point deletion (`204`), and no 7-day Supabase pause or 30-day Render Postgres expiration.
- **Rejected:** Local FAISS/ChromaDB (wiped when Render free container sleeps), Supabase/Render free DBs (expire or auto-pause).
- **Trade-off:** Qdrant Free suspends after 1 week of zero traffic, mitigated via `.github/workflows/keepalive.yml`.

### Decision 6: Retrieval Settings (Single-Stage, No Reranking)
- **Chosen:** Single-stage HNSW Cosine similarity search (`top_k=5`, `score_threshold=0.35`, strict `user_id` filter, optional `doc_ids` filter).
- **Why:** Omitting a local cross-encoder reranker keeps end-to-end latency `<2.0s`, preserves container RAM `<220 MB`, and exposes pure, interpretable Cosine scores to the UI's Retrieved Chunks Panel.
- **Rejected:** Local cross-encoder rerankers (high CPU latency + RAM spikes; alters raw scores).
- **Trade-off:** Slight precision ceiling on subtle phrasing vs. 3x faster response and zero local model memory.

### Decision 7: LLM Selection & Failover
- **Chosen:** Primary **GroqCloud `openai/gpt-oss-120b`** (~500 tok/s) with automatic failover to **Google `gemini-2.5-flash`** and **GroqCloud `openai/gpt-oss-20b`**, wrapped in the standard `AsyncOpenAI` SDK (enabling a 1-line `USE_OLLAMA=true` local privacy toggle).
- **Why:** Groq provides sub-second TTFT at $0; Gemini failover absorbs Groq `429` (8K TPM / 1K RPD) spikes cleanly.
- **Rejected:** Paid OpenAI/Anthropic APIs, Gemini-only single point of failure, and banned no-code builders (Flowise/Dify).
- **Trade-off:** Free-tier providers log traffic per standard terms; UI warns against PII and supports local Ollama mode.

### Decision 8: Grounded Prompt Design
- **Chosen:** `temperature=0.0`, strict `<evidence_chunks>` XML fencing, 1-based bracketed citations `[1]`, `[2]`, neutral reporting of contradictory documents, question-language response rule, `REFUSAL:` marker, and zero-chunk short-circuiting.
- **Why:** XML fencing stops hidden instructions inside documents from overriding system directives (Bonus B6). Deterministic empty-retrieval short-circuit eliminates LLM calls when similarity `< 0.35`.
- **Rejected:** Unfenced raw prompt concatenation and free-form source names (hard to audit via regex).

---

## 2. API Design & Error Contract

| Method & Route | Auth | Purpose | Success | Error Codes |
| :--- | :---: | :--- | :--- | :--- |
| `POST /auth/signup` | Public | Register user (Argon2id hash) + JWT | `201` | `409`, `422` |
| `POST /auth/login` | Public | Verify credentials + return JWT | `200` | `401`, `422` |
| `POST /documents` | JWT | Stream check, parse, chunk, scan, embed, upsert | `201` | `400`, `401`, `409`, `415`, `429`, `503` |
| `GET /documents` | JWT | List authenticated user's documents | `200` | `401` |
| `DELETE /documents/{doc_id}` | JWT | Purge Qdrant vectors + Neon doc row | `204` | `401`, `404`, `503` |
| `POST /ask` | JWT | Screen input, search, generate cited answer | `200` | `400`, `401`, `422`, `429`, `503` |
| `GET /health` | Public | Check Neon, Qdrant & LLM mode | `200` | - |
| `GET /metrics` | Public | Rolling p50/p95 latency, tokens, error rate | `200` | - |

---

## 3. Two-Stage Testing Strategy (M11)
1. **Stage 1 (`notebooks/01_pipeline_step_by_step.ipynb`):** Interactive step-by-step verification of extraction (including scanned/unsupported failures), Config A vs. B chunking, embeddings, retrieval scores, and guardrails with visible outputs.
2. **Stage 2 (`tests/`):** Automated `pytest` suite covering unit parsers, chunk metadata, input/doc/output guardrails, multi-tenant JWT isolation, and all HTTP status codes (`200–503`) via clean `InMemoryStore` and `InMemoryVectorStore` test doubles.
