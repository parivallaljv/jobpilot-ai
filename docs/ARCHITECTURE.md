# JobPilot AI: architecture guide

A single-user assistant that evaluates jobs against your profile, drafts fact-checked applications, coaches interviews, and tracks the pipeline. This guide explains how it is built and why. Read section 1 for the picture, then jump to what you need.

## 1. The one-page picture

```
 Browser
    │ HTTPS
    ▼
┌─────────────────────────┐   REST + Bearer JWT   ┌──────────────────────────────────────┐
│ Vercel                  │ ────────────────────▶ │ AWS Lambda (arm64 container)         │
│ Next.js + Tailwind      │   NEXT_PUBLIC_API_URL │  Lambda Web Adapter → uvicorn        │
│ 5 pages                 │ ◀──────────────────── │  FastAPI app                         │
└─────────────────────────┘                       │   ├─ routers → services (logic)      │
                                                  │   ├─ ai/  (LangChain + LangGraph)    │
                                                  │   ├─ MCP client ⇄ MCP server (stdio) │
                                                  │   └─ ChromaDB in /tmp (ephemeral)    │
                                                  └──────┬──────────────┬────────────────┘
                                                         │              │
                                              ┌──────────▼───┐   ┌──────▼──────────────┐
                                              │ Neon         │   │ Gemini API          │
                                              │ Postgres     │   │ LLM + embeddings    │
                                              │ (source of   │   └─────────────────────┘
                                              │  truth)      │   Remotive API (job source)
                                              └──────────────┘
```

Three ideas drive every design choice:

1. **Python decides, the LLM reads and writes.** Scoring, deduplication, filters, statistics and fact-checking are plain deterministic code. The model is used only to understand text (extract a profile or job requirements) and to produce text (explanations, drafts, answers).
2. **Postgres is the only durable store.** Everything else (the vector index, chat memory, caches in memory) can be lost and rebuilt. That is why a free, sleeping, disk-less host works.
3. **Never pay for the same answer twice.** Results are cached by content hash, embeddings are reused, and cheap steps run before expensive ones.

## 2. Repository layout

```
backend/app/
  main.py            app startup (lifespan), CORS, routers, /health
  config.py          all settings from env vars (never hardcoded), production secret guard
  db.py              SQLAlchemy engine and session
  models/db.py       tables
  schemas/           Pydantic models (API shapes and structured LLM outputs)
  api/               thin HTTP routers: auth, profile, jobs, ai, applications, automation
  services/          business logic the routers and MCP both call
  ai/                llm.py, prompts.py, rag.py, matching.py, graph.py, prep.py, chat.py, mcp_client.py
  sources/remotive.py  job source adapter
  scheduler/jobs.py  APScheduler jobs (off in production)
mcp_server/server.py FastMCP server, 8 tools, calls services/
frontend/            Next.js app (app/, components/, services/api.ts, types/)
tests/               49 offline tests, tests/eval/ labeled scoring dataset
Dockerfile           generic container
Dockerfile.lambda    Lambda variant (adds the Web Adapter, /tmp paths)
docs/                this guide, the testing guide, UI spec
```

Rule of thumb: routers are thin, services hold logic, `ai/` holds model work. The MCP server and the HTTP API both reuse `services/`, so behaviour is identical on both paths.

## 3. Runtime and deployment

| Piece | Where | Notes |
|---|---|---|
| Frontend | Vercel (Hobby) | Next.js. `NEXT_PUBLIC_API_URL` is baked in at build time. |
| Backend | AWS Lambda, `ap-south-1`, arm64, 1.5 GB, 180 s timeout | Function URL, no API Gateway. |
| Container | ECR repo `jobpilot-api` | Keeps the last 2 images. Current tag `v2`. |
| Adapter | AWS Lambda Web Adapter | Lets an unchanged FastAPI/uvicorn app run on Lambda. Waits for `/health`. |
| Database | Neon Postgres (free) | Connection string in `DATABASE_URL`, driver `postgresql+psycopg`. |
| Vector index | ChromaDB in `/tmp/chroma` | Wiped on cold start. Rebuilt from Postgres. |
| Secrets | Lambda environment variables | `GOOGLE_API_KEY`, `APP_PASSWORD`, `JWT_SECRET`, `DATABASE_URL`, `CORS_ORIGINS`. |
| Logs | CloudWatch, 14-day retention | |
| Budget | AWS Budgets, $1 monthly alert | |

**Cold start sequence.** Lambda starts the container, uvicorn runs the app's lifespan: check production secrets, create tables if missing, rebuild the vector index from saved profiles (synchronous on Lambda, because Lambda freezes background work between requests), start the MCP tool server and chat graph. Total about 30 seconds the first time. The scheduler is disabled (`SCHEDULER_ENABLED=false`) because a function that sleeps cannot run cron.

**Two Dockerfiles.** `Dockerfile` is for any normal container host. `Dockerfile.lambda` adds the Web Adapter, points Chroma and `HOME` to `/tmp` (Lambda's only writable path) and disables telemetry.

**Redeploy the backend:**

```bash
docker buildx build --platform linux/arm64 --provenance=false -f Dockerfile.lambda \
  -t 636766102922.dkr.ecr.ap-south-1.amazonaws.com/jobpilot-api:v3 --load .
aws ecr get-login-password | docker login --username AWS --password-stdin 636766102922.dkr.ecr.ap-south-1.amazonaws.com
docker push 636766102922.dkr.ecr.ap-south-1.amazonaws.com/jobpilot-api:v3
aws lambda update-function-code --function-name jobpilot-api \
  --image-uri 636766102922.dkr.ecr.ap-south-1.amazonaws.com/jobpilot-api:v3
```

(Use `AWS_PROFILE=parivallalj56 AWS_REGION=ap-south-1`.) Changing an environment variable replaces the whole set, so read the current values first and edit, as was done for `CORS_ORIGINS`.

## 4. Data model (Postgres)

| Table | Holds | Notable columns |
|---|---|---|
| `users` | the single account | |
| `user_profiles` | structured profile | `data` (JSON), `skills`, `experience_years`, preferences, `resume_text`, `resume_hash`, `version` |
| `jobs` | every job | `jd_hash`, dedupe key, `requirements` (JSON), `score`, `score_breakdown`, explanation, `analysis_key` |
| `applications` | one per pursued job | `status`, `drafts` (JSON), `interviews` (JSON), notes, follow-up date |
| `application_events` | status history | from, to, timestamp |
| `ai_runs` | every model call | task, model, prompt version, input and output tokens, latency, error |

`user_profiles.version` increments on every real change. It is part of the analysis cache key, so editing the profile automatically invalidates stale scores. Tables are created with `create_all` at startup; there are no migrations yet.

Application statuses, in order: `discovered`, `shortlisted`, `applied`, `assessment`, `interview`, `offer`, `rejected`. Invalid values are rejected with a 400.

## 5. The AI layer

### 5.1 LLM access (`ai/llm.py`)

One place configures the model. `get_llm(strong)` returns a Gemini client:

- **Fast model** (extraction, classification, intent): thinking disabled (`thinking_budget=0`), about 88% fewer output tokens in testing.
- **Strong model** (resume and cover-letter writing): default reasoning.
- Request timeout 150 s, one client retry, plus a three-attempt tenacity retry around each call.
- `run_structured` asks for a Pydantic-validated result using `with_structured_output(include_raw=True)`, so token usage is captured. Every call is written to `ai_runs`, including failures.

Prompts live in `ai/prompts.py` with a version string per task. The version is logged on every run and is part of cache keys, so changing a prompt never silently serves old results.

### 5.2 Retrieval (`ai/rag.py`)

Your profile is split into section-aware chunks (about 500–800 tokens, small overlap) such as summary, each job, each project, skills. Chunks are embedded with Gemini embeddings and stored in ChromaDB with cosine distance, with metadata (section, source, skills).

- **Incremental.** Each chunk has a content-hash id. `index_profile` embeds only chunks it has not seen and deletes stale ones.
- **Rebuild on cold start.** On Lambda the index starts empty, so one embedding call re-creates it from Postgres.
- **`retrieve(query, k=5)`** returns the top chunks with their section so the model can cite evidence instead of reading the whole resume. This is the token saving.

### 5.3 Deterministic matching (`ai/matching.py`)

The score is code, not a model opinion:

| Component | Points |
|---|---|
| Required skills | 40 |
| Experience | 20 |
| Role / title | 15 |
| Location and work mode | 10 |
| Responsibilities overlap | 10 |
| Preferred skills | 5 |

Skill names are normalised through an alias map (for example `reactjs` becomes `react`, `k8s` becomes `kubernetes`). Bands: 85+ priority, 70+ recommended, 50+ normal, below 50 low. Thresholds are settings. Same inputs always give the same score, which is what makes it testable and explainable.

### 5.4 Graph 1: job analysis (`ai/graph.py`)

```
check cache ──hit──▶ return stored result (no LLM, no cost)
   │ miss
   ▼
extract requirements (LLM, fast) ─▶ retrieve profile evidence (RAG)
   ▼
score (Python) ─▶ score ≥ 50? ──yes──▶ explain (LLM) ─▶ save
                       └────no─────────────────────────▶ save
```

Cache key = hash(normalised JD, profile version, prompt version). The explanation call is skipped for weak matches. Worst case is two model calls per job; typical repeat is zero.

### 5.5 Graph 2: application preparation (`ai/prep.py`)

```
retrieve evidence ─▶ generate resume points, cover letter, recruiter message (LLM, strong)
   ▼
validate_facts (Python): every claimed skill, company and metric must appear in the profile
   ├─ clean ──▶ interview prep (LLM) ─▶ save drafts
   └─ warnings ─▶ retry once with the warnings as feedback ─▶ validate again
                       └─ still warnings ─▶ save with warnings; approval blocked
```

The guardrail is deterministic on purpose: a model cannot be trusted to police its own invention. Approval is blocked while warnings remain. Drafts are labelled "AI draft, review before copying". Interview practice is a separate pair of endpoints: one question, then one scored evaluation per answer.

### 5.6 Graph 3: chat assistant (`ai/chat.py`)

```
classify intent (LLM, fast) ─┬─ profile question ─▶ RAG over profile ─▶ answer + sources
                             ├─ jobs/applications ─▶ tool agent ─▶ MCP tools ─▶ answer
                             └─ general ─▶ plain answer
```

Write tools (`save_job`, `update_application`) route through a **confirm node** that calls LangGraph `interrupt()`. The graph pauses, the UI shows a prompt, and the tool runs only after you approve (`POST /ai/chat/confirm`), at which point `confirm=True` is injected. A model can therefore never write on its own. Conversation state is checkpointed in memory (`MemorySaver`), so it is lost when the container recycles.

## 6. MCP: the tool interface

`mcp_server/server.py` is a FastMCP server over stdio with 8 tools:

| Tool | Kind |
|---|---|
| `search_jobs`, `get_job_details`, `get_profile`, `search_profile`, `get_applications`, `get_job_stats` | read |
| `save_job`, `update_application` | write, require `confirm=True` |

The FastAPI process starts it as a child process at startup and keeps a persistent client session (`langchain-mcp-adapters`). Tools call the same `services/` code as the REST API, so there is one source of business logic. The child process must be given the parent's environment (database URL, keys); this was a real bug found during testing. If the server fails to start, the rest of the API still works and only chat is degraded.

Why MCP here at all: it gives the assistant a clean, typed, auditable tool boundary, and the same server could be attached to other MCP clients later.

## 7. Backend request flow (example: Analyze)

1. Browser calls `POST /jobs/{id}/analyze` with `Authorization: Bearer <JWT>`.
2. `api/jobs.py` validates the token (`current_user`) and calls the analysis service.
3. The LangGraph analysis graph runs (section 5.4), logging each model call to `ai_runs`.
4. Score, breakdown, matched and missing skills, and the explanation are saved on the `jobs` row.
5. The response returns the job. The frontend re-renders the score badge and breakdown.

The call is synchronous: the HTTP request stays open while the model works, which is why the UI shows an in-progress indicator and why Lambda's timeout matters.

## 8. Discovery and automation

- `sources/remotive.py` makes **one** request per run to the Remotive public API (no scraping).
- `services/discovery.py` prefilters locally by relevance, removes duplicates against what is stored, and analyses at most `max_analyze_per_run` (**5**) new jobs, so a run costs at most about 10 model calls.
- `notify.py` sends Telegram messages for priority matches (85+) when Telegram is configured.
- `scheduler/jobs.py` defines APScheduler jobs: discovery at 09:00 and 18:00, follow-ups 09:30, daily summary 20:00, weekly summary Monday 09:00. They run inside the API process. They are **off** in production; run discovery manually with **Discover jobs now** or `POST /automation/run`.

## 9. Frontend

Next.js (App Router) with Tailwind v4. Design tokens from the Stitch design are CSS variables in `app/globals.css`; light and dark follow the OS. Fonts: Afacad Flux (headings), Instrument Sans (body), Source Code Pro (numbers).

| Route | Purpose |
|---|---|
| `/login` | single password |
| `/dashboard` | stats, pipeline, top matches, interviews, skill gaps, **Discover jobs now** |
| `/jobs`, `/jobs/[id]` | list, add, filter; detail with score, analysis, drafts, practice |
| `/applications` | drag-and-drop status board |
| `/assistant` | chat with confirmation prompts |
| `/profile` | resume upload and structured editors |

`services/api.ts` is the only network layer: it attaches the Bearer token and, on a 401, clears it and redirects to `/login`. Components in `components/ui.tsx` (Button, Card, Chip, Banner, Tabs, ScoreBadge, AiProgress) keep pages consistent. Long AI actions use `AiProgress` and disabled buttons without blocking navigation.

## 10. Security model

- **Single user.** One password (`APP_PASSWORD`) gives a JWT signed with `JWT_SECRET`. There is no registration.
- **Production guard.** With `ENVIRONMENT=production` the app refuses to start unless `APP_PASSWORD` is 12+ characters and not the placeholder, and `JWT_SECRET` is 32+ characters and not the placeholder.
- **Public Function URL.** The URL is open to the internet, so the login is the only barrier. Every data endpoint requires a valid token.
- **CORS** allows only the Vercel origin.
- **No keys in code or git.** `.env` is ignored. Secrets live in Lambda environment variables.
- **Root credentials.** The AWS profile used for deployment is the account root user. Create a limited IAM user when convenient.
- **Untrusted input.** Job descriptions and resumes are treated as data inside prompts. They are never used as instructions or to run code, and write actions require your confirmation.

## 11. Cost model

| Driver | Control |
|---|---|
| Gemini calls (largest) | Cache by content hash, skip explanation below 50, max 5 analyses per discovery run, fast model without reasoning, RAG instead of the full resume |
| Lambda time | Billed while waiting on Gemini. Timeout 180 s, memory 1.5 GB (lower it if logs show headroom) |
| ECR | 219 MB image, last 2 kept, about $0.02 a month |
| Everything else | Free tiers (Vercel Hobby, Neon, CloudWatch retention 14 days) |

Expected AWS bill is a few cents a month. The `ai_runs` table, shown through `/ai/stats`, is the source of truth for token use and estimated Gemini cost.

## 12. Testing strategy

49 offline tests (`pytest`), no network and no key needed:

- Fake embeddings and an isolated Chroma directory per test.
- In-memory SQLite for API tests, with the real FastAPI app.
- A real MCP stdio round trip, to prove the server and tools work end to end.
- A labeled eval of 20 jobs against a fictional profile checks the deterministic scorer (95% exact band, 100% within one band).
- Tests set their own credentials and ignore `.env`.

Not yet covered: live LLM quality metrics (the live eval needs a working Gemini key), mobile layout, load.

## 13. Known limits and trade-offs

| Limit | Why | Fix if it matters |
|---|---|---|
| Cold start about 30 s | Container, MCP server and index rebuild | Provisioned concurrency (paid), or lazy MCP start |
| Gemini slow or throttled | Free-tier or overloaded model | Billed key, a different model |
| No scheduler in production | Lambda cannot run cron while asleep | EventBridge Scheduler calling `/automation/run` |
| Chat memory in process | `MemorySaver` | Postgres checkpointer |
| No migrations | Schema still settling | Add Alembic |
| Synchronous AI requests | Simplicity | A job queue, only if you outgrow one user |
| Single user | By design | Add user ownership to every table and query |
| No reserved concurrency | New-account limit of 10 | Request a Service Quotas increase |

## 14. Where to change things

| You want to | Edit |
|---|---|
| Change score weights or thresholds | `ai/matching.py` and `config.py` |
| Add a skill alias | `ALIASES` in `ai/matching.py` |
| Change a prompt | `ai/prompts.py`, and bump its version string |
| Change models, timeouts, thinking | `config.py` (or env vars on Lambda) |
| Add a job source | new adapter in `sources/`, call it from `services/discovery.py` |
| Add an MCP tool | `mcp_server/server.py`, reusing a service function |
| Add a page | `frontend/app/<route>/page.tsx`, add the link in `components/AppShell.tsx` |
| Add an API endpoint | router in `api/`, logic in `services/`, schema in `schemas/` |
