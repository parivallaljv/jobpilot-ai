# JobPilot AI

Personal AI job-search assistant: discover jobs, score them against your profile (explainable, deterministic scoring),
prepare fact-checked application drafts, practice interviews, and track the pipeline. Single user. It never submits applications.

**Stack:** FastAPI · PostgreSQL · ChromaDB · LangChain · LangGraph · MCP (Python SDK) · Gemini · APScheduler · Next.js/Tailwind

## Architecture
```
Next.js ──► FastAPI ──► services (jobs, profile, applications, discovery)   ◄── APScheduler
              │
              ├─ LangGraph: job analysis · application prep · chat
              │      LLM (Gemini via LangChain, structured Pydantic output, retries, ai_runs logging)
              │      RAG: profile chunks ► Gemini embeddings ► ChromaDB
              └─ MCP client ──stdio──► mcp_server/server.py (8 tools ► same services ► PostgreSQL)
```
| Workflow | Nodes |
|---|---|
| Job analysis | cache check → extract requirements (LLM) → retrieve profile (RAG) → weighted score (Python) → explain (LLM, only if score ≥ 50) → save |
| Application prep | retrieve evidence → generate → deterministic fact-check (retry once with violations as feedback) → interview prep → save drafts (human approval gate) |
| Chat | intent classify → RAG answer · MCP tool agent · direct LLM; write tools pause via `interrupt()` until you confirm |

**Scoring** (`backend/app/ai/matching.py`): skills 40 · experience 20 · role 15 · location/mode 10 · responsibilities 10 · preferred skills 5.
Thresholds (85/70/50) are config. The LLM never produces the number.

**Token efficiency:** analysis cached by hash(JD + profile version + prompt version); JD requirements reused when only the profile changes;
embeddings stored per chunk hash (only changed chunks re-embed); explanation LLM call skipped for low scores; discovery prefilters/dedupes in Python
so only new, relevant jobs reach the LLM; every call logged to `ai_runs` (tokens, latency, prompt version, errors).

**Guardrails:** `validate_facts` rejects skills/numbers not in the profile and any claim of a skill the job analysis marked missing;
unresolved warnings block draft approval. MCP write tools do nothing without `confirm=True`, which the chat graph only sets after you approve.

## Run locally
```bash
cp .env.example .env            # set GOOGLE_API_KEY, APP_PASSWORD, JWT_SECRET (>=32 chars)
docker compose up -d db
python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn app.main:app --app-dir backend --reload      # run from repo root; Swagger at :8000/docs
cd frontend && npm i && echo NEXT_PUBLIC_API_URL=http://localhost:8000 > .env.local && npm run dev
```
Use Python 3.12 (chromadb wheels). Tables are created on startup (no Alembic yet).

## Tests & evaluation
```bash
.venv/bin/python -m pytest                  # 47 offline tests (fake LLM/embeddings; includes a real MCP stdio round-trip)
.venv/bin/python -m tests.eval.run_live     # live eval vs Gemini -> tests/eval/last_run.json (needs GOOGLE_API_KEY)
```
`tests/eval/data.py`: 20 hand-labeled jobs against a fictional profile. Offline result (deterministic scoring on gold requirements):
exact band agreement 95%, within one band 100% — labels were written before scoring was run and weights were not tuned to them.
JD texts are synthesized from the gold fields, so treat extraction numbers as optimistic until real postings are added.
**Live metrics (extraction F1, retrieval precision@3, unsupported-claim rate, tokens, latency) have not been run yet; add the numbers from `last_run.json` here.**

## Job sources
Manual JD paste, URL import (SSRF-guarded), and Remotive's public API (remote jobs; attribution/link-back required by their terms; one request per scheduled run).
No LinkedIn scraping. Add sources under `backend/app/sources/`.

## Deploy
Free tier: backend on a Hugging Face Docker Space (`python deploy/hf_deploy.py`, needs `HF_TOKEN`, `DATABASE_URL`, `GOOGLE_API_KEY`, `APP_PASSWORD`), Postgres on Neon (free), frontend on Vercel (root `frontend`, env `NEXT_PUBLIC_API_URL`). The Space sleeps when idle and its disk is ephemeral, so the vector store is rebuilt from Postgres at startup. The scheduler is off there; call `POST /automation/run` from an external cron.
Set `SCHEDULER_ENABLED=true` for twice-daily discovery, follow-up reminders and Telegram digests (`TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`).
