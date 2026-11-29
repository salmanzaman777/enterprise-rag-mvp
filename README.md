# Zero-Cost Production RAG Service (`enterprise-rag-mvp`)

A 100% code-based, **$0.00/month (zero credit card)** enterprise RAG service built with **FastAPI**, **React + Vite + Tailwind**, **Google `gemini-embedding-001`**, **Qdrant Cloud Free**, **Neon Serverless Postgres**, **Groq (`openai/gpt-oss-120b`) + Gemini 2.5 Flash failover**, **Llama Prompt Guard 2**, and **Langfuse Cloud Free** — deployed as a unified multi-service app on **Vercel**.

---

## Live Production Deployment (Bonus B8 — Verified Live)
- **Web Application (Business Portal):** https://enterprise-rag-mvp.vercel.app
- **REST API Base URL:** https://enterprise-rag-mvp.vercel.app
- **Swagger OpenAPI Docs:** https://enterprise-rag-mvp.vercel.app/docs
- **Health Check Endpoint:** https://enterprise-rag-mvp.vercel.app/health

---

## Clean Layered Structure

```text
enterprise-rag-mvp/
├── backend/
│   ├── app/
│   │   ├── config.py          # Typed env settings & constants
│   │   ├── schemas.py         # Pydantic v2 Swagger request/response schemas
│   │   ├── db.py              # Neon Serverless Postgres (users & documents) + test double
│   │   ├── auth.py            # Argon2id password hashing + JWT auth dependency
│   │   ├── guardrails.py      # Input screening, Prompt Guard 2, XML fencing, output cite/leak checks
│   │   ├── ingestion/
│   │   │   ├── parsers.py     # PDF, DOCX (incl. tables), PPTX (incl. notes), MD, TXT
│   │   │   └── chunker.py     # Config A (fixed 500-char) & Config B (structure-aware 512-tok)
│   │   ├── retrieval.py       # Gemini embeddings + L2 norm + Qdrant HNSW Cosine search
│   │   ├── generation.py      # AsyncOpenAI dual-LLM gateway (Groq -> Gemini failover / Ollama)
│   │   ├── observability.py   # Langfuse tracing + rolling p50/p95 & token metrics
│   │   └── main.py            # Thin FastAPI routes (zero business logic)
│   ├── evals/
│   │   ├── corpus/            # 5 enterprise docs (PDF, DOCX, PPTX, MD, TXT)
│   │   ├── golden_set.json    # 35 labelled Qs (Direct, Multi, Unanswerable, Urdu/Arabic, Adversarial)
│   │   └── run_eval.py        # 1-command A/B evaluation & docs/EVAL.md updater
│   ├── notebooks/             # Stage-1 executed Jupyter verification notebook
│   ├── tests/                 # Stage-2 pytest unit & end-to-end API suite
│   ├── requirements.txt       # Minimal production runtime deps (<220 MB RAM)
│   ├── requirements-dev.txt   # Local dev/eval/notebook deps
│   ├── .python-version        # Pinned Python 3.12 runtime for Vercel
│   └── Dockerfile             # Optional backend-only container build
├── frontend/                  # React + Vite + Tailwind Business UI
├── dev.py                     # Single-command launcher for backend + frontend dev servers
├── Dockerfile                 # Optional unified multi-stage Docker container
├── vercel.json                # Multi-service Vercel deployment (Frontend + FastAPI)
└── docs/
    ├── ARCHITECTURE_BLOCK_DIAGRAM.pdf  # Single-page TOGAF system architecture & flow
    ├── DESIGN.md              # 8 mandatory architectural decisions & API contract
    ├── EVAL.md                # Golden set results, Config A vs B, failure analysis
    ├── API_KEYS_ZERO_COST_SETUP.md
    ├── DEMO_SCRIPT_AND_CHECKLIST.md
    └── AI_USAGE_LOG.md
```

---

## Quickstart Setup

### 1. Configure Free-Tier API Keys
Follow [docs/API_KEYS_ZERO_COST_SETUP.md](docs/API_KEYS_ZERO_COST_SETUP.md) (~10 mins, zero card) and copy `.env.example` to `.env`:
```bash
cp .env.example .env
```

### 2. Install Dependencies
```bash
cd backend && pip install -r requirements.txt
cd ../frontend && cp .env.example .env && npm install
```

### 3. Run Both Servers (One Command)
From the project root:
```bash
python dev.py
```
- **Frontend UI:** http://localhost:5173
- **Swagger API Docs:** http://127.0.0.1:8000/docs
- **Stop both:** Press `Ctrl+C`

<details>
<summary>Or run backend and frontend separately</summary>

```bash
# Backend
cd backend && uvicorn app.main:app --reload --port 8000

# Frontend
cd frontend && npm run dev
```

</details>

---

## How to Run Tests & Evaluation

### Stage-1 Pipeline Notebook
Open `backend/notebooks/01_pipeline_step_by_step.ipynb` (executed with live Gemini embeddings & Groq grounded answering outputs), or regenerate/re-run it:
```bash
cd backend
python notebooks/build_and_run_notebook.py
```

### Stage-2 Pytest Suite
```bash
cd backend
pip install -r requirements-dev.txt
pytest -v
```

### Reproducible 35-Question Evaluation (A/B Comparison)
```bash
cd backend
python -m evals.run_eval            # Full live API run (updates evals/results.json & docs/EVAL.md)
python -m evals.run_eval --offline  # Deterministic offline smoke check
```
