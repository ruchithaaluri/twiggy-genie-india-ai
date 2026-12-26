# Final Submission Checklist — India AI Open Round 2

**Project:** Twiggy + Genie  
**Date:** 2026-12-25  
**Readiness Verdict:** **Conditionally Ready** (Code, 36/36 backend tests, live Gemini `gemini-3.5-flash-lite` verification `3/3`, deterministic M6 eval `44/44`, real-Chrome 20-step E2E `13/13`, zero-cost deployment manifests, and docs are complete; live Docker/PostgreSQL host run, optional external Vercel/Render/Neon deployment, demo video, dataset redistribution check, and Git commit/push require your confirmation).

---

## 1. Competition Requirement Compliance
- [x] M1: Registration, login, logout revocation, profile (diet, allergens, city, budget), `POST /api/eval/token`.
- [x] M2: Restaurant search, menu retrieval (`R001`..`R120`, `D0001`..`D3000`), distance ETA, cart, order lifecycle (`PLACED` → `DELIVERED` / `CANCELLED`).
- [x] M3: Official MCP Python SDK Streamable HTTP server at `/mcp`, Bearer auth, exact 8 tools, single-use bound `CONF-...` tokens.
- [x] M4: Genie AI agent using the same `/mcp` tools, multi-turn edits, clarifying questions, explicit order confirmation, SSE tool trace.
- [x] M5: All 6 backend-enforced safety guardrails (allergens, diet, budget + ₹2,000, prompt injection defense, confirmation binding, cross-user auth).
- [x] M6: Reproducible evaluation script running all 40 intents + adversarial scenarios (`eval/report.json`, `eval/report.md`).
- [x] M4/M6 Live Google Gemini Free-Tier verification (`VERIFIED` — `3/3` scenarios passed on `gemini-3.5-flash-lite`, `0` cost, [eval/live_llm_report.json](./eval/live_llm_report.json)).
- [ ] Live Docker Compose + PostgreSQL verification (`BLOCKED` — needs Docker host; Alembic SQLite + Postgres `--sql` verified).

## 2. Repository & Secrets Hygiene
- [x] `.env` is NOT present in workspace and is excluded in `.gitignore`.
- [x] `.env.example` contains placeholder values only.
- [x] No hardcoded API keys, passwords, or Bearer tokens in source files.
- [x] Local SQLite databases (`*.db*`), `.venv/`, `node_modules/`, and `.next/` are excluded in `.gitignore`.
- [x] No stray `.db` / `.sqlite` files in workspace.
- [ ] Remove local `twiggy_genie_v1.zip` or keep excluded (`twiggy_genie_v1.zip` is already in `.gitignore`; extracted dataset in `dataset/twiggy_genie_v1/` is preserved).

## 3. Documentation Readiness
- [x] [README.md](./README.md) — Setup, env vars, DB import, `/mcp` & `/api/eval/token` guide, measured results, deployment, limitations.
- [x] [ARCHITECTURE.md](./ARCHITECTURE.md) — End-to-end architecture diagram (`Frontend → Genie → LLM → MCP Client → MCP Server → Commerce Backend → PostgreSQL`), DB schema, ETA/fee models, threat mitigations.
- [x] [SECURITY.md](./SECURITY.md) & [docs/PHASE3_SECURITY_REPORT.md](./docs/PHASE3_SECURITY_REPORT.md) — Guardrail enforcement & adversarial negative test matrix.
- [x] [REQUIREMENT_EVIDENCE_MATRIX.md](./REQUIREMENT_EVIDENCE_MATRIX.md) — Complete requirement-to-evidence mapping.
- [x] [EVALUATION_SUMMARY.md](./EVALUATION_SUMMARY.md) — Honest breakdown of measured vs blocked metrics.
- [x] [DEMO_SCRIPT.md](./DEMO_SCRIPT.md) — 8-step live competition walkthrough with backup plans.
- [x] [VERIFICATION_REPORT.md](./VERIFICATION_REPORT.md), [PHASE3_RELEASE_REPORT.md](./PHASE3_RELEASE_REPORT.md), [PHASE4_EVALUATOR_REPORT.md](./PHASE4_EVALUATOR_REPORT.md).

## 4. Dataset Availability & Integrity
- [x] Original dataset preserved untouched in `dataset/twiggy_genie_v1/` (`restaurants.json`, `restaurants.csv`, `dishes.json`, `dishes.csv`, `intents.json`, `README.md`).
- [x] Exact IDs (`R001`–`R120`, `D0001`–`D3000`) preserved by `backend/scripts/import_dataset.py`.

## 5. Test Evidence & Screenshots
- [x] Backend `pytest -v`: **38 / 38 passed** (`test_cities_pan_india.py` `2/2`, `test_gemini_integration.py` `4/4`, `test_langgraph_llm_pipeline.py` `2/2`, all guardrails & MCP tests).
- [x] Live Google Gemini check (`backend/scripts/verify_live_gemini.py`): **3 / 3 passed** (`gemini-3.5-flash-lite`, `$0.00`).
- [x] Deterministic M6 Eval (`eval/run_eval.py --provider local_structured`): **44 / 44 passed** (`0` violations).
- [x] Real-Chrome 20-step E2E + mobile `390x844` check (`scripts/browser_e2e_verify.py`): **13 / 13 checkpoints passed** (`0` console/page/5xx errors).
- [x] Phase 4 Evaluator (`eval/phase4_results.json`): NL (`11/11`), Adversarial (`13/13`), MCP (`6/6`).
- [x] Screenshots captured in `docs/screenshots/01_landing.png` through `11_mobile_390px.png`.

## 6. Demo Video, Deployment, Dataset License & GitHub Checks (User Action Required)
- [ ] **Dataset Redistribution License Check:** `dataset/twiggy_genie_v1/README.md` specifies competition usage without an explicit public redistribution license. Confirm whether `dataset/twiggy_genie_v1/*` may remain staged in the public repository; if not, run `git rm -r --cached dataset/twiggy_genie_v1` and add `dataset/` to `.gitignore` before committing.
- [ ] **Optional Live Zero-Cost Deployment:** Follow [docs/ZERO_COST_DEPLOYMENT.md](./docs/ZERO_COST_DEPLOYMENT.md) and [render.yaml](./render.yaml) to deploy Neon (PostgreSQL) + Render Free (Backend + `/mcp`) + Vercel Hobby (Frontend).
- [ ] **Run Docker + PostgreSQL Check:** On a Docker-enabled machine, run `docker compose config && docker compose up --build -d` and complete [docs/DOCKER_POSTGRES_VERIFICATION.md](./docs/DOCKER_POSTGRES_VERIFICATION.md).
- [ ] **Record Demo Video:** Follow [DEMO_SCRIPT.md](./DEMO_SCRIPT.md) (4–5 minutes) showing registration, discovery, Genie multi-turn + guardrails, order tracking, and external MCP client execution.
- [ ] **Verify Brief-Unlock & Visibility Rule:** Confirm competition rules allow public repository creation, verify `.env` is ignored (`git status` / `git check-ignore -v .env`), then commit and push to GitHub.
