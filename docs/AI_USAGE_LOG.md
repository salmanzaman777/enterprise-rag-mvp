# AI Usage Documentation (`AI_USAGE_LOG.md`)

In accordance with Section 8 (AI Usage Policy), below is the complete transparent record of AI tools, models, configuration, and prompts used during the architecture and development of this project.

## 1. Tools & Models Used
- **Architecture & Engineering Assistant:** Antigravity Agentic Coding Assistant (Google Gemini model family)
- **Runtime Inference Models:**
  - Primary Generation: `openai/gpt-oss-120b` via GroqCloud OpenAI-compatible endpoint
  - Failover Generation: `gemini-2.5-flash` (Google Gemini OpenAI-compatible endpoint) -> `openai/gpt-oss-20b` (GroqCloud)
  - Embeddings: `gemini-embedding-001` (768-dim Matryoshka truncation + L2 normalization)
  - Input Safety Classifier: `meta-llama/llama-prompt-guard-2-86m` via GroqCloud
  - Evaluation Judge: `gemini-2.5-flash` with `qwen/qwen3.8-27b` / `openai/gpt-oss-20b` failover (`temperature=0.0`)

## 2. Relevant Configuration Settings
- `temperature=0.0` for grounded deterministic generation and evaluation judging
- `top_k=5`, `similarity_threshold=0.35`, Cosine distance
- `chunk_size_tokens=512`, `chunk_overlap_ratio=0.15` (Config B structure-aware)
- `max_file_size_bytes=15 MB`, `max_pdf_pages=50`, `min_chars_per_pdf_page=50`
- `external_timeout_seconds=20.0`, `max_retries=2`

## 3. Key Prompts Used During Development
1. **Architecture & Rubric Audit Prompt:** *"Deeply review the enterprise RAG development plan against all 15 Mandatory and 8 Bonus rubric items, identifying memory, multi-tenant security, table extraction, and guardrail gaps."*
2. **Backend Layer Implementation Prompt:** *"Implement a simple, learner-readable layered FastAPI service (`config`, `schemas`, `db`, `auth`, `guardrails`, `ingestion/`, `retrieval`, `generation`, `observability`, `main`) with strict per-user JWT isolation, Neon+Qdrant atomic operations, and HTTP 200–503 contracts."*
3. **Evaluation & Test Corpus Prompt:** *"Generate a 5-format enterprise corpus (PDF, DOCX, PPTX, MD, TXT) with tables and an intentional contradiction, a 35-question multilingual & adversarial golden set, and a reproducible Config A vs Config B evaluation runner."*
4. **Frontend UI Prompt:** *"Build a clean React + Vite + Tailwind SPA with auth, drag-and-drop upload, document management, and an explicit Retrieved Chunks Inspector showing chunk count and exact Cosine scores."*
5. **Local Verification & Git Readiness Prompt:** *"Verify local execution against all cloud services, audit trainer repo requirements, run live evals and notebook outputs, and prepare clean GitHub submission."*

## 4. Verification & Chat History Note
- Every module, schema, guardrail regex, chunking rule, and evaluation formula was directly verified through executed Stage-1 Jupyter notebook outputs ([01_pipeline_step_by_step.ipynb](../backend/notebooks/01_pipeline_step_by_step.ipynb)), Stage-2 `pytest` tests (`20 passed`), and live Swagger UI testing ([docs/screenshots/](screenshots/)).
- Raw multi-session chat transcripts are intentionally excluded from the public repository to prevent accidental exposure of local paths or credentials and are provided separately alongside the assignment submission.
