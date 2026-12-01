# JobPilot AI: manual testing guide

Walk through this top to bottom. Each step says what to do, what you should see, and what a failure usually means.

## 0. Before you start

| Item | Value |
|---|---|
| Frontend | https://jobpilot-ai-red-omega.vercel.app |
| Backend API | https://oxpcjocsjo4dwnqgqhjzx4y7he0vlefh.lambda-url.ap-south-1.on.aws |
| Login | the `APP_PASSWORD` value in your `.env` (single user, no username) |
| Database | Neon Postgres (shared by the live site and your local `.env`) |

Things that look like bugs but aren't:

- **First request after idle takes about 30 seconds.** Lambda is starting a container, starting the MCP tool server and rebuilding the vector store. Wait for it.
- **AI actions are slow and sometimes fail.** Gemini (`gemini-3.5-flash`) was throttled when this was written. A single call can take 1–5 minutes or time out at 150 seconds. Failures show the backend's message. Retry later or use a billed Gemini key.
- **Gemini's free tier allows about 20 requests a day.** Analyze, prepare and chat all count. Budget your testing.
- **The vector store is wiped on every cold start** and rebuilt from your saved profile. Nothing is lost, but the first AI action after a cold start does one extra embedding call.

Keep a notepad open. Record anything unexpected with the step number.

### Test data

Use this job description for steps 4 to 9. It's deliberately close to a typical AI-engineer role so the match score is meaningful.

```
Title: AI Engineer
Company: Acme Labs
Location: Bengaluru, India (Hybrid)
Experience: 2+ years

We are hiring an AI Engineer to build LLM-powered products.

Required: Python, FastAPI, PostgreSQL, LLM application development, RAG,
REST APIs, Docker.
Preferred: LangChain, LangGraph, AWS, TypeScript, Next.js.

Responsibilities:
- Build and ship retrieval-augmented generation pipelines
- Design and expose REST APIs for AI features
- Evaluate and monitor LLM output quality and cost
- Collaborate with product on user-facing features
```

You also need a **PDF resume** (your own, or any text-based PDF; scanned images won't extract).

---

## 1. Health and login (about 2 minutes)

| # | Action | Expected |
|---|---|---|
| 1.1 | Open `<backend>/health` in a browser. | `{"status":"ok"}` (up to 30 s on a cold start). |
| 1.2 | Open the frontend. | Redirects to `/login`. No side navigation is shown. |
| 1.3 | Type a wrong password and click **Sign in** (the button stays disabled until you type something). | An error message appears. You stay on the login page. |
| 1.4 | Type the correct password and click **Sign in**. | You land on `/dashboard`. |
| 1.5 | Reload the page. | You stay signed in. |
| 1.6 | Click **Sign out** (bottom left). | Back to `/login`. Visiting `/dashboard` again redirects to login. |

If 1.4 hangs for over 40 seconds and shows a network error, check CORS: the backend's `CORS_ORIGINS` must equal the exact Vercel URL (no trailing slash).

## 2. Empty dashboard (1 minute)

On a fresh database the Dashboard shows four cards (**Jobs tracked**, **Applied**, **Response rate**, **Follow-ups due**) at 0 or "–", a seven-stage **Pipeline** row (Discovered, Shortlisted, Applied, Assessment, Interview, Offer, Rejected), and empty states for **Top matches**, **Upcoming interviews** and **Skills to learn**.

Check: response rate shows `–`, not `0%`. Missing rates should never render as zero.

## 3. Profile (10 minutes, uses 1 AI call)

Open **Profile**.

| # | Action | Expected |
|---|---|---|
| 3.1 | Upload your PDF resume. | A progress indicator shows. After a while the form fills with Name, Summary, Skills, Years of experience, work history, education and projects. |
| 3.2 | Read each section against your real resume. | Facts match. Note any invented company, title or skill. That would be an extraction bug. |
| 3.3 | Upload the **same PDF again**. | It returns quickly and says the resume was reused. No new AI call is made. Verify later in the AI Observability data (section 12). |
| 3.4 | Edit a skill (add "Docker") and a project line. Click **Save profile**. | **Save profile** was disabled until you changed something, and it greys out again after saving. |
| 3.5 | Set **Preferred roles** (AI Engineer), **Preferred locations** (Bengaluru), **Minimum salary**, and work modes. Save. | Saved without an AI call. |
| 3.6 | Reload the page. | Everything you saved is still there. |
| 3.7 | Try to save an empty **Name**. | A validation message appears. The save is refused. |
| 3.8 | Upload a non-PDF file (rename a `.txt` to `.pdf`). | A readable error appears, not a crash. |

Why 3.4 matters: each profile change bumps `profile_version`, which invalidates cached job analyses. Expect every job to need re-analysis afterwards (step 5.6).

## 4. Add a job (5 minutes)

Open **Jobs**.

| # | Action | Expected |
|---|---|---|
| 4.1 | Use the add form. Fill **Title**, **Company**, **Location**, and paste the sample JD into **Description** (the placeholder says "Paste the full job description (50+ characters)…"). Click **Add job**. | The job appears in the list with no score yet. |
| 4.2 | Add the exact same job again. | It is refused or merged. Duplicates are blocked by a normalised company + title + URL key. |
| 4.3 | Add a job with a description shorter than the minimum. | A validation message appears. |
| 4.4 | Try the URL import with a real careers page. | A job is created from the page text. This one uses an AI call. A login-walled page (LinkedIn) should fail with a clear message. |
| 4.5 | Use the search box and the **Min score** filter. | The list filters. Searching by title, company or text works. |

## 5. Analyze a job (10 minutes, uses 1–2 AI calls)

Open the sample job (click it). The page follows the Job Detail design: header with title and company, tabs, a score badge.

| # | Action | Expected |
|---|---|---|
| 5.1 | Click **Analyze match** (on a job not yet analyzed). | An in-progress indicator shows and navigation stays usable. It may take 30 s to several minutes. |
| 5.2 | When done, read the score. | A number from 0 to 100 and a band: **priority** (85+), **recommended** (70+), **normal** (50+), or **low** (below 50). |
| 5.3 | Open the breakdown. | Six parts: skills /40, experience /20, role /15, location and mode /10, responsibilities /10, preferred /5. They add up to the total. Missing skills and matched skills are listed. |
| 5.4 | Check the explanation text. | It cites real profile facts. If the score is below 50, there is **no** explanation, by design. |
| 5.5 | Click **Re-check match** (the button's name once a job is analyzed) without changing anything. | It returns immediately and a **Cached** chip appears. No new AI call. |
| 5.6 | Edit your profile (step 3.4), then click **Re-check match**. | It does a fresh analysis, because the profile version changed. |
| 5.7 | Click **Force refresh**. | It re-runs even though nothing changed, and the Cached chip disappears. |

Sanity check on the score: add "Docker" to your profile. The skills portion should go up, never down. Remove a required skill and it should go down. The score is deterministic Python, so the same inputs must always give the same number.

## 6. Application drafts and fact-check (15 minutes, uses 2–3 AI calls)

On the same job:

| # | Action | Expected |
|---|---|---|
| 6.1 | Before analyzing a new job, try **Prepare application**. | Empty state says to analyze the job first. |
| 6.2 | On the analyzed job, click **Prepare application**. | Progress indicator, then a tailored resume summary, cover letter, recruiter message and interview prep. |
| 6.3 | Read the drafts against your profile. | No invented employers, degrees, years or metrics. |
| 6.4 | Look for a **Fact-check warning** banner. | If the model claims something your profile doesn't support, the banner names it. Approval is blocked while warnings exist. |
| 6.5 | The drafts have five tabs: Tailored summary, Resume bullets, Cover letter, Recruiter message, Interview questions. Open **Cover letter** and click **Copy**. | The button changes to "Copied" and the text is on your clipboard. Paste it somewhere to confirm. |
| 6.6 | Click **Approve drafts** (when no warnings). | The status changes to approved. The drafts carry an "AI draft, review before copying" label. |
| 6.7 | Check **Applications**. | An application record now exists for the job. |
| 6.8 | Click **Regenerate** and confirm the prompt. | Drafts are replaced and a new generation runs (uses AI calls). |

To force a fact-check warning: temporarily remove a skill from your profile that the JD requires, then prepare again. The warning logic is deterministic Python, so a stated skill with no evidence in the profile must be flagged.

## 7. Interview practice (5 minutes, uses 2 AI calls)

| # | Action | Expected |
|---|---|---|
| 7.1 | In the **Practice interview** section click **Start practice**. | One question is shown, based on the JD and your profile. **Next question** gives another. |
| 7.2 | Type an answer into "Type your answer…" and click **Evaluate answer**. | Scored feedback with strengths and improvements. |
| 7.3 | Submit an empty or one-word answer. | It is refused or scored low, with no crash. |

## 8. Applications board (10 minutes, no AI)

Open **Applications**. This is a drag-and-drop board.

| # | Action | Expected |
|---|---|---|
| 8.1 | Find your application. | It sits in a column matching its status. |
| 8.2 | Drag it to **Applied**. | It moves and persists after reload. The change is recorded as an event with a timestamp. |
| 8.3 | On the card click **Interview**, enter a **Round** (for example "Technical 1") with an optional date, and click **Add**. | The interview appears on the card, and under **Upcoming interviews** on the Dashboard if it has a future date. |
| 8.4 | Move it through Assessment, Interview, Offer. | Each move persists. |
| 8.5 | Change the status through the **Status** dropdown instead. | Same result as dragging. |
| 8.6 | Try an invalid status through the API (section 11). | `400` with the list of valid statuses. |
| 8.7 | Leave an application in **Applied** with a past follow-up date and open the Dashboard. | **Follow-ups due** counts it. |

## 9. Dashboard with data (5 minutes)

| # | Check | Expected |
|---|---|---|
| 9.1 | **Jobs tracked** and **analyzed** counts. | Match what you see on Jobs. |
| 9.2 | **Pipeline** counts. | Match the Applications board columns. |
| 9.3 | **Top matches**. | Highest scores first. Clicking opens the job. |
| 9.4 | **Skills to learn**. | Skills most often missing across analyzed jobs. |
| 9.5 | **Response rate** after moving one application to Interview. | A real percentage now, shown with a monospace tabular number. |

## 10. AI assistant (15 minutes, uses 2–6 AI calls)

Open **AI assistant**. Each message does one cheap classification call, then routes to profile search, a tool-using agent, or a plain answer.

| # | Message | Expected route and result |
|---|---|---|
| 10.1 | "What are my strongest skills?" | Profile route. Answers from your profile with sources. |
| 10.2 | "Show my top 3 jobs" | Tool route (`search_jobs`). Lists jobs from your database. |
| 10.3 | "Why is the AI Engineer job a 65?" | Reads the stored breakdown and explains it. |
| 10.4 | "Show my interviews" or "What applications do I have?" | Tool route (`get_applications`). |
| 10.5 | "Save the Acme Labs job" | A **confirmation prompt** appears. Nothing is saved yet. |
| 10.6 | Decline the prompt. | The job is **not** saved. |
| 10.7 | Ask again and approve. | The job is saved. Confirm on the Jobs or Applications page. |
| 10.8 | "Tell me a joke" | General route. A plain answer with no tools. |
| 10.9 | "Move the Acme application to interview" | Confirmation prompt first, because it's a write. |

Chat memory is in-process. It resets when Lambda recycles the container, so a long idle gap means the assistant forgets earlier messages. That is expected.

If the assistant says tools are unavailable, the MCP server failed to start in the container. Check the Lambda logs (section 13) for `chat graph unavailable`.

## 11. API checks with curl (10 minutes, no AI except where noted)

Set these in your terminal:

```bash
API=https://oxpcjocsjo4dwnqgqhjzx4y7he0vlefh.lambda-url.ap-south-1.on.aws
TOKEN=$(curl -s -X POST $API/auth/login -H 'content-type: application/json' \
  -d '{"password":"YOUR_APP_PASSWORD"}' | python3 -c 'import sys,json;print(json.load(sys.stdin)["access_token"])')
H="Authorization: Bearer $TOKEN"
```

| # | Command | Expected |
|---|---|---|
| 11.1 | `curl -s -o /dev/null -w "%{http_code}" $API/jobs` | `401` (no token) |
| 11.2 | `curl -s $API/auth/me -H "$H"` | Your user |
| 11.3 | `curl -s $API/jobs -H "$H"` | JSON list of jobs |
| 11.4 | `curl -s $API/dashboard/stats -H "$H"` | Counts that match the Dashboard |
| 11.5 | `curl -s -X PATCH $API/applications/ID -H "$H" -H 'content-type: application/json' -d '{"status":"nonsense"}'` | `400` listing valid statuses |
| 11.6 | `curl -s $API/ai/stats -H "$H"` | Calls, tokens, estimated cost, error count |
| 11.7 | `curl -s "$API/ai/runs" -H "$H"` | Recent AI calls with task, model, tokens, latency |
| 11.8 | `curl -s -X POST $API/automation/run -H "$H"` | Runs discovery (up to 5 new jobs analyzed). **Uses AI calls.** |

Swagger UI is at `<backend>/docs` if you prefer clicking.

## 12. Discovery (10 minutes, uses up to about 10 AI calls)

The scheduler is off in production, so discovery runs only when you press **Discover jobs now** on the Dashboard (or call `POST /automation/run`).

| # | Action | Expected |
|---|---|---|
| 12.1 | Click **Discover jobs now**. | It fetches from the Remotive public API (one request), filters by relevance in Python, removes duplicates, and analyzes at most **5** new jobs. |
| 12.2 | Check **Jobs**. | New jobs with scores. |
| 12.3 | Click it again right away. | No duplicates are created, and already-analyzed jobs are not analyzed again. |
| 12.4 | If you configured Telegram, check for a message for any 85+ match. | Only priority jobs notify. |

## 13. Cost and observability (5 minutes)

After the steps above:

1. `GET /ai/stats` should show roughly one call per AI step you did. Step 3.3 (same resume again) and step 5.5 (cached analysis) should have added **zero** calls. If they added calls, caching is broken.
2. `GET /ai/runs` shows `latency_ms`, token counts and `error` per call. Look for `error` values and for latencies above 150 s.
3. AWS side:

```bash
export AWS_PROFILE=parivallalj56 AWS_REGION=ap-south-1
aws logs tail /aws/lambda/jobpilot-api --since 30m          # app logs
aws lambda get-function-configuration --function-name jobpilot-api \
  --query '[MemorySize,Timeout,LastUpdateStatus]'
```

Look for `chat ready with 8 MCP tools` and `vector store synced`. A `REPORT` line shows `Max Memory Used`. If it is far below 1536 MB, lowering memory saves money.

## 14. Error and edge cases (10 minutes)

| # | Scenario | Expected |
|---|---|---|
| 14.1 | Sign in, then delete the token in browser storage and reload. | Redirects to `/login`. |
| 14.2 | Open a job URL with a made-up id, `/jobs/does-not-exist`. | A not-found message, not a blank page or crash. |
| 14.3 | Analyze while Gemini is throttled. | The backend's message appears and offers retry. The job stays unanalyzed. Nothing partial is saved. |
| 14.4 | Add a job with HTML or very long text in the description. | Stored safely and rendered as text. |
| 14.5 | Narrow the browser to phone width. | Side navigation becomes a top bar. Layout is not broken. This was not fully checked during development. |
| 14.6 | Switch your OS between light and dark. | The theme follows. Text stays readable. |
| 14.7 | Open two tabs and change status in one. | The other shows it after a reload. |

## 15. Automated tests (2 minutes)

```bash
cd /Users/projects/TFavt/JobHunt
.venv/bin/python -m pytest -q          # expect: 49 passed
```

They run offline with fake embeddings and an in-memory database, so they need no Gemini key. They cover auth (including the production secret guard), profile upload and reuse, jobs and dedupe, chunking and scoring, the analysis cache, the prep fact-checker, status transitions, and a real MCP stdio round trip.

The labeled scoring eval (20 jobs) is `tests/eval/test_scoring_eval.py`. Offline it gives 95% exact band agreement and 100% within one band. `tests/eval/run_live.py` needs a working Gemini key and has never completed on the free tier, so there are no live extraction or retrieval metrics yet.

## Pass criteria

You can call the deployment good when:

- Sections 1, 2, 8 and 9 pass (they need no AI).
- At least one full run of 3, 5, 6 and 10 succeeds, even if slowly.
- Caching steps 3.3 and 5.5 show no extra AI calls.
- No step shows another person's data, an invented fact in a draft without a warning, or a write action performed without confirmation.

## Quick troubleshooting

| Symptom | Likely cause | Check |
|---|---|---|
| Login works, then every page errors | CORS | Backend `CORS_ORIGINS` equals the Vercel URL exactly |
| 502 or timeout on any AI action | Gemini slow, throttled or over quota | `GET /ai/runs`, error column |
| Assistant says tools are unavailable | MCP subprocess failed at start | Lambda logs for `chat graph unavailable` |
| Scores look wrong for a skill | Alias missing | `ALIASES` in `backend/app/ai/matching.py` |
| Profile data vanished | Pointing at a different database | Neon connection string in Lambda env vs `.env` |
| Everything is slow after a break | Cold start | Wait about 30 seconds, then retry |
