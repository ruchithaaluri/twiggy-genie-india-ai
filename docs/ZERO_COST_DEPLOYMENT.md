# Zero-Cost Deployment Guide (₹0 Target Architecture)

This guide configures a legitimate **₹0** production-style deployment without paid plans, billing upgrades, or custom domains.

> **Important Pre-Publication Rule:** Do **not** deploy publicly or push raw competition dataset files to a public repository until you verify competition rules and brief-unlock/redistribution permissions.

---

## Target Architecture & Verified Free-Tier Limits

| Layer | Provider | Platform Subdomain | Verified Free-Tier Limits & Constraints |
|---|---|---|---|
| **Frontend** | **Vercel Hobby** | `https://<project>.vercel.app` | **Strictly non-commercial**; 100 GB fast data transfer/mo, 1M edge/function requests/mo, 4 CPU-hrs/mo; resources pause on limit (no overage billing). |
| **Backend + `/mcp`** | **Render Free Web Service** | `https://<service>.onrender.com` | **750 free instance hrs/mo** per workspace; 0.1 CPU / 512 MB RAM; **spins down after 15 min idle** (~1 min cold-start wake delay); ephemeral local disk (never rely on local SQLite here). |
| **PostgreSQL DB** | **Neon Free PostgreSQL** | Managed TLS (`*.neon.tech`) | **1 GB storage/project**, **100 CU-hrs/mo**, scales to zero after 5 min idle; **does NOT expire after 30 days** (unlike Render Free Postgres which expires at 30 days). |
| **LLM (Genie)** | **Google Gemini API Free Tier** | `generativelanguage.googleapis.com` | `gemini-3.5-flash-lite` free of charge (~10–15 RPM / ~250K TPM / ~500 RPD typical Flash-Lite project quotas, resets midnight PT; prompts/outputs may be used by Google to improve products). |
| **Source Hosting** | **GitHub Free** | `github.com/<user>/<repo>` | Unlimited public/private repos for standard Git & GitHub Actions CI. |

---

## Step 1: Neon Free PostgreSQL Database
1. Create a Neon project (free tier, no credit card required).
2. Copy the PostgreSQL connection string (`postgresql://...?sslmode=require`).
   - `backend/app/config.py` (`normalize_database_url`) automatically normalizes `postgres://` and `postgresql://` to `postgresql+psycopg://` for SQLAlchemy 2 + `psycopg` v3.

## Step 2: Render Free Web Service (FastAPI + `/mcp` + Genie)
1. Use the root [render.yaml](../render.yaml) Blueprint (or create a Web Service with `plan: free`, `buildCommand: pip install -r backend/requirements.txt`, `startCommand: cd backend && alembic upgrade head && python scripts/import_dataset.py && uvicorn app.main:app --host 0.0.0.0 --port $PORT`, `healthCheckPath: /health`).
2. Set secret/environment variables in Render Dashboard (**never** commit secrets):
   - `SECRET_KEY` = random >=32-character secret (`openssl rand -hex 32`)
   - `DATABASE_URL` = your Neon connection string
   - `LLM_PROVIDER` = `gemini`
   - `LLM_MODEL` = `gemini-3.5-flash-lite`
   - `LLM_API_KEY` = your Google AI Studio free-tier key
   - `CORS_ORIGINS` = `https://<your-vercel-app>.vercel.app,http://localhost:3000`
3. **Internal `/mcp` Port Binding:** `get_settings().resolved_mcp_server_url` automatically uses `http://127.0.0.1:${PORT}/mcp` when Render injects `PORT`.
4. **Public Endpoints Once Live:**
   - Health: `https://<render-app>.onrender.com/health`
   - REST API Docs: `https://<render-app>.onrender.com/docs`
   - Remote MCP (Streamable HTTP + Bearer): `https://<render-app>.onrender.com/mcp`
   - Eval Token: `POST https://<render-app>.onrender.com/api/eval/token`

## Step 3: Vercel Hobby Frontend (Next.js 15)
1. Import the repository into Vercel Hobby with **Root Directory** set to `frontend`.
   - [frontend/next.config.ts](../frontend/next.config.ts) automatically skips `output: "standalone"` when `VERCEL=1` is set.
2. Add Environment Variable in Vercel:
   - `NEXT_PUBLIC_API_URL` = `https://<render-app>.onrender.com`
3. Deploy and verify `https://<your-vercel-app>.vercel.app` connects to `/health`, `/api/auth/register`, `/api/restaurants`, `/api/chat/stream`, and `/orders/[id]`.

## Known Free-Tier Operational Caveats
- **Cold Starts:** After 15 minutes of inactivity on Render Free, the first request takes ~30–60 seconds to wake the backend and Neon compute (~1–2s). Open `/health` before starting a live demo!
- **Eval Rate Limits:** Running all 40 M6 dataset intents live against Gemini Free Tier (~150–180 total requests across turns) can trigger `15 RPM` throttling; use `--provider local_structured` for CI and run focused live Gemini checks in batches.
