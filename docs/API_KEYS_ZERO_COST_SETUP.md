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

## 7. Free Deployment (Render Backend + Vercel Frontend — Bonus B8)
1. **Backend on Render (https://render.com):**
   - Push `enterprise-rag-mvp` to a **public GitHub repository**.
   - Click **New + -> Web Service** -> connect your GitHub repo.
   - **Root Directory:** `backend` | **Runtime:** `Python 3` (or `Docker`).
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - **Instance Type:** `Free` (512 MB RAM).
   - Add all `.env` variables under **Environment -> Environment Variables** (remember to update `ALLOWED_ORIGINS` with your Vercel URL once deployed!).
2. **Frontend on Vercel (https://vercel.com):**
   - Click **Add New -> Project** -> import the same GitHub repo.
   - **Root Directory:** `frontend` | **Framework Preset:** `Vite`.
   - Add **Environment Variable:** `VITE_API_BASE_URL=https://your-render-app.onrender.com`
   - Click **Deploy**!
