# Evaluation Report (`EVAL.md`)

**Execution Mode:** `live-api (gemini-embedding-001 + groq/gemini)` | **Golden Set Size:** `35 questions`  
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
python -m evals.run_eval            # Full live API evaluation (Gemini + Groq)
python -m evals.run_eval --offline  # Deterministic offline pipeline check
```

## 4. Failure Analysis (Config B)
- Zero retrieval or guardrail failures observed on Config B in this run.

- **Configuration Trade-Off Note:** Config B splits at Markdown `H1-H3` boundaries, preserves full tables (preventing mid-row splits across the PDF travel cap and DOCX SLA tables), and prepends `[Document | Section]` headers so live semantic retrieval prioritizes exact sections.
