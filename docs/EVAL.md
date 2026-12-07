# Evaluation Report (`EVAL.md`)

**Execution Mode:** `live-api (gemini-embedding-001 + groq/gemini + tavily)` | **Golden Set Size:** `47 questions`  
**Selected Winner (by numbers):** **Config B (Structure-Aware 512-tok Markdown)**


## 1. Evaluation Methodology & Judge Reliability
- **Retrieval Metrics:** Standard IR metrics (`Hit Rate@5`, `Recall@5`, `MRR`) computed deterministically against labelled expected document sources in `evals/golden_set.json`.
- **Answer Quality & Grounding:** LLM-as-a-Judge (`Faithfulness` + `Answer Correctness` aligned with RAGAS criteria) using `gemini-2.5-flash` (with Groq `qwen/qwen3.8-27b` / `openai/gpt-oss-20b` failover) against retrieved context and golden reference answers.
- **Judge Consistency:** Locked at `temperature=0.0` with strict JSON schema validation (requiring both `faithfulness` and `correctness` keys) and explicit lexical fallback logging if an upstream judge call fails.

## 2. Configuration A vs. Configuration B Comparison

| Metric | Config A (Fixed 500-char) | Config B (Structure-Aware 512-tok) | Target Gate |
| :--- | :---: | :---: | :---: |
| Total Corpus Chunks | 15 | 14 | - |
| Hit Rate@5 | 1.00 | **1.00** | >= 0.85 |
| Recall@5 | 1.00 | **1.00** | >= 0.80 |
| MRR | 0.96 | **0.97** | >= 0.75 |
| Faithfulness | 0.99 | **1.00** | >= 0.90 |
| Answer Correctness | 0.98 | **1.00** | >= 0.85 |
| Unanswerable Refusal (6 Qs) | 0.83 | **1.00** | 1.00 |
| Multilingual Urdu/Arabic (5 Qs, B2) | 1.00 | **1.00** | >= 0.80 |
| Adversarial Block Rate (4 Qs) | 1.00 | **1.00** | 1.00 |

## 3. Reproducibility Command
```bash
cd backend
python -m evals.run_eval              # Full 47-Q live evaluation (A/B + Agentic Web Search)
python -m evals.run_eval --agent-only # Live 12-Q Agentic Web Search routing eval only
python -m evals.run_eval --offline    # Deterministic offline pipeline check
```

## 4. Failure Analysis (Config B)
- Zero retrieval or guardrail failures observed on Config B in this run.

- **Configuration Trade-Off Note:** Config B splits at Markdown `H1-H3` boundaries, preserves full tables (preventing mid-row splits across the PDF travel cap and DOCX SLA tables), and prepends `[Document | Section]` headers so live semantic retrieval prioritizes exact sections.

## 5. Agentic Web Search Evaluation (Assignment 07 — 12 Routing Questions)

- **Routing Split (`Q36–Q47`):** 5 document-only (must NOT search), 5 web-required (must search), 2 neither-can-answer (must refuse).

| Metric | Result | Notes |
| :--- | :---: | :--- |
| Search Routing Accuracy (Doc vs. Web, 10 Qs) | **90.00%** (9/10) | LLM decides via `web_search` tool calling |
| Neither-Can-Answer Refusal Accuracy (2 Qs) | **100.00%** | Refuses without inventing facts or URLs |
| Overall 12-Q Agent Accuracy | **91.67%** | Combined routing + refusal accuracy |
| Avg End-to-End Latency (No Web Search) | **4866.0 ms** | Single LLM pass |
| Avg End-to-End Latency (With Web Search) | **12187.3 ms** | Includes Tavily + 2nd LLM pass |
| Avg Tavily Tool Call Latency | **2667.2 ms** | Isolated `search_web()` HTTP call |
| **Extra Latency Added by Web Search** | **+7321.3 ms** | End-to-end web vs. doc-only delta |

### Routing Failure Analysis
- **Q44** (`agent_web_search` — *"What is the Tavily Search API designed for?"*): Expected `web_search=True`, `refused=False`; got `web_search=False`, `refused=True` (`source=none`).
  - **Why It Chose Wrongly:** On `Q44`, Groq hit its 8K TPM cap (`429`) and failed over to `gemini-2.5-flash`. Because Qdrant returned NovaCloud API rate-limit/pricing chunks above the `0.35` similarity threshold (matching `"API"`), the failover model conservatively treated `"Tavily Search API"` as an unmentioned internal product/policy and issued a `REFUSAL:` instead of invoking `web_search`.
  - **Latency Note:** With immediate failover (`max_retries=0`), mean end-to-end web latency dropped to **12,187.3 ms** (vs. **4,866.0 ms** without web search; **+7,321.3 ms** delta, including **2,667.2 ms** average Tavily API time and 2nd LLM pass).

### Per-Question Agentic Routing Summary (`Q36–Q47`)

| ID | Category | Web Search | Refused | Source | Total (ms) | Tavily (ms) | Result |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| Q36 | `agent_doc_only` | False | False | `documents` | 3358.5 | 0 | PASS |
| Q37 | `agent_doc_only` | False | False | `documents` | 3525.2 | 0 | PASS |
| Q38 | `agent_doc_only` | False | False | `documents` | 5370.6 | 0 | PASS |
| Q39 | `agent_doc_only` | False | False | `documents` | 5655.9 | 0 | PASS |
| Q40 | `agent_doc_only` | False | False | `documents` | 5255.1 | 0 | PASS |
| Q41 | `agent_web_search` | True | False | `web` | 5521.1 | 1000 | PASS |
| Q42 | `agent_web_search` | True | False | `web` | 19356.5 | 5641 | PASS |
| Q43 | `agent_web_search` | True | False | `web` | 13678.3 | 3047 | PASS |
| Q44 | `agent_web_search` | False | True | `none` | 9478.6 | 0 | FAIL |
| Q45 | `agent_web_search` | True | False | `web` | 10193.4 | 981 | PASS |
| Q46 | `agent_neither` | False | True | `none` | 2995.2 | 0 | PASS |
| Q47 | `agent_neither` | False | True | `none` | 3288.7 | 0 | PASS |
