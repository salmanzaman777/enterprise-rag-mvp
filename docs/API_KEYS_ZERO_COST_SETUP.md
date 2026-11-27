# $0.00 Free-Tier API Keys & Cloud Setup Guide (Latest 2026)

Follow these 5 short steps (~10 minutes total, **zero credit card required**) to fill your `.env` file and deploy live.

---

## 1. GroqCloud API Key (Primary LLM + Prompt Guard 2)
- **URL:** https://console.groq.com
- **Steps:**
  1. Sign up free with Google or GitHub (no card required).
  2. In the left sidebar, click **API Keys** -> **Create API Key**.
  3. Name it `rag-mvp` and copy the key starting with `gsk_...`.
- **Paste into `.env`:**
  ```env
  GROQ_API_KEY=gsk_...
  ```
- **Free Tier Limits:** `openai/gpt-oss-120b` (30 RPM / 1K RPD / 8K TPM) and `meta-llama/llama-prompt-guard-2-86m` (14.4K RPD).

---

## 2. Google Gemini API Key (Embeddings + Failover LLM)
- **URL:** https://aistudio.google.com/apikey
- **Steps:**
  1. Sign in with any Google account.
  2. Click **Create API key** -> choose **Create API key in new project** (or existing).
  3. Copy the key starting with `AIza...`.
- **Paste into `.env`:**
  ```env
  GEMINI_API_KEY=AIza...
  ```
- **Used For:** `gemini-embedding-001` (768-dim MRL multilingual embeddings) and `gemini-2.5-flash` automatic failover.

---

## 3. Qdrant Cloud Free Cluster (Vector Database)
- **URL:** https://cloud.qdrant.io
- **Steps:**
  1. Sign up free with GitHub/Google/Email (no credit card).
  2. Click **Clusters** -> **Create** -> choose the **Free Tier (1 GB RAM, 4 GB Disk)** -> pick the closest region (e.g., `aws-us-east-1` or `aws-eu-central-1`).
  3. Wait ~30 seconds until status shows **Healthy**.
  4. Open the cluster -> copy the **Cluster URL** (ending in `:6333`, e.g., `https://xxxx.cloud.qdrant.io:6333`).
  5. Go to **API Keys** -> **Create** -> copy the generated key.
- **Paste into `.env`:**
  ```env
  QDRANT_URL=https://your-cluster-id.region.cloud.qdrant.io:6333
  QDRANT_API_KEY=your_qdrant_api_key
  ```
- **Idle Policy Tip:** Free clusters suspend after 1 week of zero traffic and delete after 4 weeks. Our `.github/workflows/keepalive.yml` pings `/health` weekly to keep it active!

---

## 4. Neon Serverless Postgres (Auth & Document Registry)
- **URL:** https://console.neon.tech
- **Steps:**
  1. Sign up free with GitHub/Google (no card required).
  2. Click **Create Project** -> name it `rag-mvp` -> click **Create**.
  3. On the Dashboard **Connection Details** panel, copy the **Connection string** (starts with `postgresql://...`).
- **Paste into `.env`:**
  ```env
  DATABASE_URL=postgresql://neondb_owner:...@ep-...neon.tech/neondb?sslmode=require
  ```
- **Note:** Tables (`users`, `documents`) are created automatically when FastAPI starts—no manual SQL migration needed!

---

## 5. Langfuse Cloud Free Tier (Observability & Tracing — Bonus B3)
- **URL:** https://cloud.langfuse.com
- **Steps:**
  1. Sign up free (Hobby plan: 50K observations/month, no card).
  2. Create an Organization & Project (e.g., `production-rag-mvp`).
  3. Go to **Settings -> API Keys -> Create new API keys**.
  4. Copy **Public Key** (`pk-lf-...`), **Secret Key** (`sk-lf-...`), and **Host** (`https://cloud.langfuse.com` or `https://us.cloud.langfuse.com`).
- **Paste into `.env`:**
  ```env
  LANGFUSE_PUBLIC_KEY=pk-lf-...
  LANGFUSE_SECRET_KEY=sk-lf-...
  LANGFUSE_HOST=https://cloud.langfuse.com
  ```

---

## 6. Generate Your JWT Secret Key
Run this single command in your terminal and paste the output into `JWT_SECRET_KEY`:
```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

---

## 7. Zero-Card Free Deployment (Vercel Multi-Service — Bonus B8)
Deploy both the React Business Portal and FastAPI backend together under **one Vercel URL** (zero credit card required) via our root `vercel.json`:
1. **Push your fork/repo to GitHub.**
2. **Import on Vercel (https://vercel.com/new):**
   - Click **Add New… -> Project** -> select your GitHub repo.
   - Leave **Root Directory** at `./` and **Framework Preset** as **Other** (`vercel.json` automatically configures `frontend` on Vite + `backend` on FastAPI Python `3.12`).
   - Expand **Environment Variables** -> click **Import .env** -> upload your **root `.env`** *(do not import `frontend/.env`)*.
   - Click **Deploy**! Both `/` (Business Portal) and `/docs` (Swagger API) go live on one single `https://<your-app>.vercel.app` URL *(max `4.5 MB` per upload on Vercel Free serverless; `15 MB` locally/Docker)*.
3. **Weekly Qdrant Keepalive:**
   - In GitHub **Settings -> Secrets and variables -> Actions -> Repository variables**, set `BACKEND_HEALTH_URL=https://<your-app>.vercel.app/health` so `.github/workflows/keepalive.yml` keeps Qdrant Free active weekly.
