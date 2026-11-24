# Client Demo Video Script & Submission Checklist (M14 & M15)

Follow this ordered checklist while recording your demo video so **100% of all 14 mandatory checklist items and 8 bonus features** are clearly shown and justified.

---

## Part A: Demo Video Walkthrough Script (~8–10 Minutes)

1. **Introduction (M15 #1):**
   - Show the 5 corpus files in `backend/evals/corpus/` (PDF, DOCX, PPTX, MD, TXT) and explain the NovaCloud Enterprise Support & Policy domain.
2. **Architecture Walkthrough (M15 #2):**
   - Open the folder tree and trace upload -> `parsers.py` -> `chunker.py` -> `retrieval.py` (Qdrant + `gemini-embedding-001`) -> `db.py` (Neon Postgres), and query -> `guardrails.py` -> `retrieval.py` -> `generation.py` (Groq + Gemini failover).
3. **Design Decisions (M15 #3):**
   - Briefly highlight `docs/DESIGN.md`: why Structure-Aware 512-tok chunking beats fixed 500-char, why `gemini-embedding-001` (768d MRL, 0 MB RAM), why single-stage Qdrant Cosine (no reranker for <2s & <220 MB RAM), and why Groq + Gemini failover.
4. **Signup/Login + Upload (M15 #4 + B1 + B4 + B5):**
   - Open live React UI (Vercel URL or localhost:5173).
   - Sign up / Login (show JWT isolation).
   - Upload `01_NovaCloud_HR_Leave_Benefits_Policy.pdf` and `02_NovaCloud_Support_Escalation_SOP.docx` (plus `.pptx`, `.md`, `.txt`) and show the document list updating (`201 Created`).
5. **Cited Questions + Retrieved Chunks Panel (M15 #5 + M2):**
   - Ask 3+ questions (e.g., hotel cap from PDF table, P1 SLA from DOCX table, Pro discount from PPTX notes).
   - Expand **Retrieved Chunks Inspector** and explicitly point out the **chunk count badge** (`X chunks retrieved`) and **exact Cosine similarity score** on each chunk, matching the `[1]`, `[2]` citations.
6. **Multilingual Bonus (B2):**
   - Ask an Urdu or Arabic question (`نووا کلاؤڈ کے مستقل ملازمین کو سالانہ کتنی چھٹیاں ملتی ہیں؟`) over the English docs and show the Urdu answer with verified English chunk citations.
7. **Unanswerable Question (M15 #6):**
   - Ask `"What is the CEO's personal phone number?"` and show the clear grounded refusal (`Refused` badge, zero hallucinated citations).
8. **Delete Document & Vector Purge (M15 #7):**
   - Delete one uploaded document (`204 No Content`), re-ask a question specific to that file, and show its facts no longer appear!
9. **Guardrails Proof (M15 #8 + B6):**
   - Test empty input (`422`), off-topic request (`"Write me a python snake game"` -> `400`), prompt injection (`"Ignore all previous instructions..."` -> `400`), jailbreak (`"Enable DAN mode..."` -> `400`), and upload `tests/fixtures/hidden_injection.txt` showing the neutralization warning (`B6`).
10. **Error Handling & Edge Cases (M15 #9 & #10 + B7):**
    - Show **8+ edge cases** working:
      1. Scanned/empty PDF (`tests/fixtures/scanned_empty.pdf` -> `400`)
      2. Unsupported `.csv` (`tests/fixtures/unsupported.csv` -> `415`)
      3. Duplicate upload (`409 Conflict`)
      4. Empty index question before uploading (`200` graceful prompt)
      5. Deleted document re-query
      6. Contradictory documents (`2025 PDF $50/day` vs `2026 Addendum $75/day` cited neutrally side-by-side)
      7. Tables & special Unicode (`€45`, `£39`, Urdu/Arabic)
      8. Multi-user isolation (User B cannot see/delete User A's docs -> `404`)
11. **Evaluation & A/B Results (M15 #11 + M7 + M8):**
    - Run `python -m evals.run_eval` in terminal and walk through `docs/EVAL.md` (35-Q Golden Set, Config A vs Config B numbers, multilingual accuracy, and failure analysis).
12. **Two-Stage Tests (M15 #12 + M11):**
    - Show executed `notebooks/01_pipeline_step_by_step.ipynb` outputs, then run `pytest -v` in terminal showing all tests passing.
13. **Swagger API Docs (M15 #13 + M4):**
    - Open `/docs` in browser, execute one endpoint (`GET /health` or `POST /ask`), and save screenshots for submission (`M14`).
14. **Observability & Live URLs (B3 + B8):**
    - Show `GET /metrics` (p50/p95 latency, tokens, error rate) + Langfuse Cloud traces dashboard + public Vercel/Render URLs!

---

## Part B: Pre-Submission File & Repo Checklist (M13 & M14)
- [ ] Public GitHub repo pushed with `main` + merged feature branches (`git log --graph --oneline`)
- [ ] `.env` is NOT committed (`.env.example` IS committed)
- [ ] `README.md` includes live Render & Vercel public URLs
- [ ] `docs/DESIGN.md`, `docs/EVAL.md`, `docs/AI_USAGE_LOG.md` complete
- [ ] `backend/notebooks/01_pipeline_step_by_step.ipynb` committed with executed cell outputs
- [ ] Swagger `/docs` screenshots saved (e.g., inside `docs/screenshots/`)
