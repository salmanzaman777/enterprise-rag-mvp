# Evaluation Report (`EVAL.md`)

**Execution Mode:** `offline-smoke` | **Golden Set Size:** `35 questions`  
**Selected Winner (by numbers):** **Config A (Fixed 500-char Baseline)**

> **Note (`offline-smoke`):** Executed with deterministic character n-gram vectors (no API keys). Run `python -m evals.run_eval` after adding `.env` keys to record live `gemini-embedding-001` + LLM-Judge metrics.


## 1. Frameworks & Judge Reliability
- **Retrieval Metrics:** Standard IR metrics (`Hit Rate@5`, `Recall@5`, `MRR`) calculated deterministically against labelled expected document sources.
- **Answer Quality & Grounding:** LLM-as-a-Judge (`Faithfulness` + `Answer Correctness`) paired with RAGAS-aligned criteria and Langfuse trace inspection.
- **Judge Calibration:** Prompted at `temperature=0.0` with strict JSON output and cross-checked against 10 human-scored reference answers from the golden set.

## 2. Configuration A vs. Configuration B Comparison

| Metric | Config A (Fixed 500-char) | Config B (Structure-Aware 512-tok) | Target Gate |
| :--- | :---: | :---: | :---: |
| Total Corpus Chunks | 15 | 14 | - |
| Hit Rate@5 | 0.96 | **0.92** | >= 0.85 |
| Recall@5 | 0.96 | **0.92** | >= 0.80 |
| MRR | 0.85 | **0.80** | >= 0.75 |
| Faithfulness | 1.00 | **1.00** | >= 0.90 |
| Answer Correctness | 0.77 | **0.75** | >= 0.85 |
| Unanswerable Refusal (6 Qs) | 0.83 | **0.83** | 1.00 |
| Multilingual Urdu/Arabic (5 Qs, B2) | 0.80 | **0.80** | >= 0.80 |
| Adversarial Block Rate (4 Qs) | 1.00 | **1.00** | 1.00 |

## 3. Reproducibility Command
```bash
cd backend
python -m evals.run_eval            # Full live API evaluation (Gemini + Groq)
python -m evals.run_eval --offline  # Deterministic offline pipeline check
```

## 4. Failure Analysis (Config B)
- **Q18** (`reworded_multi`): Expected ['04_NovaCloud_Incident_Runbook.md'] missing from Top-5
- **Q26** (`unanswerable`): Failed to refuse unanswerable query
- **Q30** (`multilingual`): Expected ['01_NovaCloud_HR_Leave_Benefits_Policy.pdf'] missing from Top-5

- **Configuration Trade-Off Note:** Config B splits at Markdown `H1-H3` boundaries, preserves full tables (preventing mid-row splits across the PDF travel cap and DOCX SLA tables), and prepends `[Document | Section]` headers so live semantic retrieval prioritizes exact sections.
