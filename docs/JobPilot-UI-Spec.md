# JobPilot AI — UI Feature Spec (complete)

---

Single-user personal app: find jobs, get an explainable match score, prepare fact-checked application drafts, practice interviews, track the pipeline. **The app never submits applications.**

---

**Contents:** [Global rules](#global-rules-for-any-ui) · [1 Login](#1-login--session) · [2 Dashboard](#2-dashboard) · [3 Jobs](#3-jobs-list-add-discover) · [4 Job detail](#4-job-detail-the-core-screen) · [5 Applications](#5-applications-tracker) · [6 Assistant](#6-ai-assistant-chat) · [7 Profile](#7-profile-resume--preferences)

---

## Global rules for any UI
- **Backend:** `http://localhost:8000` (Swagger at `/docs`). JSON everywhere except resume upload (multipart).
- **Auth:** `Authorization: Bearer <token>` on every call except `/auth/login`. On any `401` → clear token, go to login.
- **Errors:** non-2xx returns `{"detail": "<message>"}`. Show the message. `422` = user-fixable, `502` = AI provider failed (offer retry), `503` = chat unavailable.
- **AI calls are slow:** extraction/analysis/drafts can take 10–120 s. Every AI button needs a visible in-progress state, must be disabled while running, and the page must not look frozen. Never block navigation.
- **Never claim more than the data says:** AI-generated text must be visually marked as a draft; fact-check warnings must be prominent (see job detail).
- **Match recommendation bands** (config, default): `priority` ≥85 · `recommended` ≥70 · `normal` ≥50 · `low` <50. Score is 0–100. `null` score = not analyzed yet.
- **Application statuses (fixed order):** `discovered → shortlisted → applied → assessment → interview → offer`, plus `rejected`. User moves jobs manually.
- **Work modes:** `onsite`, `hybrid`, `remote`. Dates are ISO-8601 (UTC, no timezone suffix).
- **Empty/loading/error states** are required on every list and panel.
- Primary user device: desktop browser; should degrade acceptably on mobile.

---

## 1. Login / session

**Purpose:** protect the single-user app with one password.

### UI
- Password field + "Sign in". Inline error on wrong password. No registration, no "forgot password".
- Token stored client-side; sign-out clears it.

### API
- `POST /auth/login` `{ "password": string }` → `{ "access_token", "token_type": "bearer" }` (valid 7 days). `401` wrong password.
- `GET /auth/me` → `{ "id", "name" }` (use to check the session on load).

### Rules
- Any `401` anywhere redirects to login. After login go to the dashboard.

---

## 2. Dashboard

**Purpose:** at-a-glance state of the job search plus a way to trigger discovery and see AI usage.

### Elements
1. **Headline stats:** total jobs, analyzed jobs, average match score, applied count, response rate %, interview rate %, offers, follow-ups due.
2. **Pipeline:** count per status (7 statuses). Clicking a status opens Applications filtered by it.
3. **Upcoming interviews:** date/time, job, company, round — soonest first. Empty: "None scheduled".
4. **Skills to learn:** most frequently *missing* skills across analyzed jobs (skill + number of jobs).
5. **"Discover jobs now" button** → runs discovery; show a result summary (fetched / relevant / new / analyzed, any errors, priority matches as links to job detail).
6. **AI observability panel (can be its own tab/page):** per-task table — calls, input tokens, output tokens, avg latency (ms), errors, estimated cost. Optional recent-runs list.
7. **Top matches** (optional enhancement): `GET /jobs?sort=score&limit=5`.

### API
- `GET /dashboard/stats` →
```json
{ "jobs_total": 0, "jobs_analyzed": 0, "avg_match_score": null,
  "by_status": {"discovered":0,"shortlisted":0,"applied":0,"assessment":0,"interview":0,"offer":0,"rejected":0},
  "applied_total": 0, "response_rate_pct": null, "interview_rate_pct": null, "offers": 0,
  "top_missing_skills": [["Kubernetes", 4]], "due_followups": 0,
  "upcoming_interviews": [{"job":"","company":"","round":"","at":"2026-12-03T10:00:00"}] }
```
  Rates are `null` until something is applied — render "–", not 0.
- `POST /automation/run` → `{ "fetched", "relevant", "new", "analyzed", "priority": [{"id","title","score"}], "errors": [string] }` (slow; analyzes new jobs with the AI).
- `GET /ai/stats` → `[{ "task","calls","input_tokens","output_tokens","avg_latency_ms","errors","est_cost_usd|null" }]`
- `GET /ai/runs?limit=50` → `[{ "id","task","model","prompt_version","input_tokens","output_tokens","latency_ms","error","created_at" }]`

---

## 3. Jobs (list, add, discover)

**Purpose:** collect jobs from three entry points, then browse/filter/sort them by fit.

### Elements
1. **Add job** — three modes:
   - *Paste JD text* (AI extracts title/company/location/mode/experience/salary).
   - *Import URL* (page fetched + AI extraction).
   - *Manual form* (title, company, description required; others optional).
   Result message: "Added" or "Already tracked" (duplicate → link to the existing job). Show extraction failures verbatim (e.g. "page needs JavaScript; paste the JD text instead").
2. **Discover** — button/search box: optional keyword → fetch from the configured source, filter by relevance, dedupe, analyze new jobs. Shows the same summary as the dashboard.
3. **Filters:** free text, title, company, location, work mode, "my experience (years)" (hides jobs requiring more), min salary, discovered since, min score. **Sort:** newest | best match. Pagination (`limit` ≤ 200, `offset`).
4. **Job row/card:** title, company, location, work mode, source, discovered date, **score badge with recommendation band** or "not analyzed", matched/missing skill chips (if analyzed). Click → job detail. Delete action with confirmation.

### API
- `POST /jobs` `{title, company, description(≥20 chars), location?, work_mode?, source_url?, experience_min?, salary_min?, posted_at?}`
- `POST /jobs/from-text` `{description(≥50 chars), source_url?}`
- `POST /jobs/import-url` `{url}` — http(s) public URLs only; private/localhost rejected (`422`).
  All three → `{ "job": Job, "duplicate": boolean }`.
- `POST /jobs/search` `{ "query"?: string }` → discovery summary (see dashboard).
- `GET /jobs?q=&title=&company=&location=&work_mode=&max_experience=&min_salary=&since=&min_score=&sort=newest|score&limit=&offset=` → `Job[]`
- `DELETE /jobs/{id}` → `204`

### Job object
```json
{ "id":"", "title":"", "company":"", "location":"", "work_mode":"", "description":"", "source_url":"", "source":"manual|url|remotive",
  "posted_at":null, "discovered_at":"", "salary_min":null, "experience_min":null,
  "required_skills":[], "matched_skills":[], "missing_skills":[],
  "match_score":null, "score_breakdown":{}, "requirements":{}, "recommendation":"", "match_explanation":"" }
```
### Notes
- Jobs from `source: "remotive"` must show a visible "via Remotive" link to `source_url` (source terms).
- Duplicates are detected by normalized company+title+location and by URL.

---

## 4. Job detail (the core screen)

**Purpose:** understand fit, then prepare and practice. Sections appear progressively: Job → Analysis → Tracking → Drafts → Practice.

### 1. Header
Title, company, location, work mode, salary/experience if known, link to the original posting. Actions: **Analyze**, **Shortlist**, **Prepare application**.

### 2. Match analysis (after Analyze)
- Big score (0–100) + recommendation band + AI explanation paragraph.
- **Matched** vs **missing** skills (chips). Missing skills can be linked to "skills to learn".
- **Score breakdown**: six bars `skills 40, experience 20, role 15, location_mode 10, responsibilities 10, preferred 5` — each `{ratio 0–1, points, max}`; show points/max. The score is computed by code, not the AI; the explanation is AI text.
- "Re-check" (cheap; cached) vs "Force fresh analysis" (re-runs the AI). Show a "cached result" hint when `cached: true`.
- Collapsible full job description.

### 3. Tracking
- If no application: **Shortlist** button. If tracked: status pill (links to Applications).

### 4. Application drafts (after Prepare)
Requires the job to be analyzed first (`422 "Analyze the job first"`).
- Tailored summary, resume bullets, cover letter, recruiter message — each with **copy** button; clearly labelled AI draft.
- **Fact-check warnings** (`warnings[]`): prominent banner listing unsupported claims (e.g. "Claims skill not in profile: Terraform"). When `validated` is false, **Approve is disabled** and the user is told to Regenerate or edit.
- States: `approved: false` → "Needs your review"; `approved: true` → "Approved ✔".
- Buttons: **Approve drafts**, **Regenerate** (replaces drafts; confirm first).
- **Interview questions** by category: technical (10), resume_based (5), jd_based (5), system_design (3), scenario (2).

### 5. Interview practice
- Start → shows question "n of total · category"; textarea for the answer; **Evaluate**; **Next question**.
- Feedback: score /10, strengths, improvements, key points of an ideal answer.

### API
- `GET /jobs/{id}` → Job
- `POST /jobs/{id}/analyze?force=false` → `{ "job": Job, "cached": bool, "breakdown": { skills|experience|role|location_mode|responsibilities|preferred: {ratio, points, max} } }`
- `POST /jobs/{id}/save` → `{ application_id, status, created }`
- `GET /applications/by-job/{id}` → `null` or application object **plus** `drafts` (below)
- `POST /jobs/{id}/prepare?force=false` → drafts (existing drafts are returned unless `force=true`):
```json
{ "pack": { "tailored_summary":"", "resume_bullets":[], "cover_letter":"", "recruiter_message":"", "skills_claimed":[] },
  "interview": { "technical":[], "resume_based":[], "jd_based":[], "system_design":[], "scenario":[] },
  "warnings": [], "validated": true, "approved": false, "profile_version": 2, "generated_at": "" }
```
- `POST /jobs/{id}/prepare/approve` → drafts (`422` if warnings remain)
- `POST /jobs/{id}/practice/question` `{ "index": 0 }` → `{ index, total, category, question }` (index wraps around)
- `POST /jobs/{id}/practice/answer` `{ question, answer }` → `{ "score": 0-10, "strengths":[], "improvements":[], "ideal_points":[] }`

### Rules
- Preparing drafts also shortlists the job automatically.
- Drafts are never sent anywhere; the user copies them out.

---

## 5. Applications (tracker)

**Purpose:** manual pipeline management so nothing is lost; the app never auto-applies.

### Elements
- **Board or grouped list** by status: discovered, shortlisted, applied, assessment, interview, offer, rejected (drag-and-drop or status dropdown).
- **Card:** job title, company, score badge, applied date, follow-up date (highlight overdue), notes preview, interview count, "has drafts" indicator. Click → job detail.
- **Edit:** status, notes (recruiter, salary, comments), follow-up date.
- **Add interview:** round name, date/time (optional), notes. List scheduled interviews on the card.
- Filter by status; empty state points to Jobs → Shortlist.

### API
- `GET /applications?status=` → `[{ "id","job_id","title","company","status","match_score","applied_at","follow_up_at","notes","interviews":[{"round","at","notes"}],"has_drafts" }]`
- `PATCH /applications/{id}` `{ status?, notes?, follow_up_at? }` → application. Invalid status → `422`.
- `POST /applications/{id}/interviews` `{ round, at?, notes? }` → application.
- `POST /jobs/{id}/save` → creates an application (status `shortlisted`); idempotent.

### Rules
- Setting `applied` stamps `applied_at` automatically.
- Adding an interview moves `shortlisted/applied/assessment` → `interview` automatically.
- Status history is kept server-side; conversion stats use it, so moving a card backwards never loses data.
- Follow-up reminders: due ones are counted on the dashboard (and sent to Telegram if configured).

---

## 6. AI assistant (chat)

**Purpose:** one conversational interface that knows the user's profile, jobs and applications.

### Elements
- Message list (user/assistant), input box, send. Conversation continues via `thread_id` (keep it client-side; new thread = new chat).
- **Sources:** for answers about the user's own experience, show collapsible cited chunks `[1] (section) text…`.
- **Confirmation card:** when the assistant wants to change data (save a job, update an application) the API returns `pending_confirmation`. Show exactly what will happen (`name` + `args`) with **Approve** / **Decline**. The input is disabled until the user decides.
- Suggested prompts: "Find my best jobs today", "Why is this job a 65% match?", "Which skill should I improve?", "Show my upcoming interviews", "Find jobs requiring FastAPI and RAG", "Save my top three matching jobs", "What experience do I have with RAG?".
- Error states: `503` chat unavailable (AI/tool server not running), `502` AI failure (retry).

### API
- `POST /ai/chat` `{ "message": string(1–4000), "thread_id"?: string }` →
```json
{ "thread_id": "", "reply": "", "pending_confirmation": null,
  "sources": [{ "ref": 1, "section": "project", "relevance": 0.82, "text": "" }] }
```
  `pending_confirmation` = `null` or `[{ "name": "save_job", "args": { "job_id": "…" } }]`.
- `POST /ai/chat/confirm` `{ "thread_id", "approve": boolean }` → same shape as chat (the follow-up reply).

### How it routes (for UX expectations)
Profile/experience questions → answered from the resume knowledge base with citations. Job/application/stats questions → uses tools against the database. General career advice → direct answer. Read actions run immediately; **write actions always need approval**.

---

## 7. Profile, resume & preferences

**Purpose:** the central context for matching and drafts. Accuracy here limits everything else.

### Elements
1. **Resume upload** (PDF ≤ 5 MB): drag-drop; progress "Extracting profile…" (can take a minute). Result says whether the resume was **reused** (identical file → no AI call). Show "resume ingested" status and the profile **version** number.
2. **Review & edit extracted profile** (AI output may be wrong — make correction easy):
   - name, summary, total years of experience
   - skills (tag input)
   - experience entries (company, title, start, end, highlight bullets) — add/remove/reorder
   - projects (name, description, skills) — add/remove
   - education (institution, degree, year)
3. **Job preferences:** preferred roles, preferred locations, work modes (onsite/hybrid/remote multi-select), minimum salary.
4. **Save** with dirty-state indicator. A save that changes content bumps the version, which invalidates cached analyses (tell the user their old scores will be recomputed on next check).

### API
- `POST /profile/resume` multipart field `file` → `{ "profile": Profile, "reused": bool }`. Errors: `400` not a PDF, `413` too large, `422` unreadable/scanned PDF, `502` AI failure.
- `GET /profile` → Profile
- `PUT /profile` `{ data?: ProfileData, preferences?: Preferences }` → Profile
```json
{ "data": { "name":"", "summary":"", "skills":[], "experience_years":0,
    "experience":[{"company":"","title":"","start":"","end":"","highlights":[]}],
    "education":[{"institution":"","degree":"","year":""}],
    "projects":[{"name":"","description":"","skills":[]}] },
  "preferences": { "preferred_roles":[], "preferred_locations":[], "work_modes":[], "min_salary":null },
  "version": 1, "has_resume": false }
```
### Rules
- Until a resume/profile exists, analysis and drafts produce poor results — the dashboard and jobs page should nudge the user here first.
