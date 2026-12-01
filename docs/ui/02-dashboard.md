# Dashboard

**Purpose:** at-a-glance state of the job search plus a way to trigger discovery and see AI usage.

## Elements
1. **Headline stats:** total jobs, analyzed jobs, average match score, applied count, response rate %, interview rate %, offers, follow-ups due.
2. **Pipeline:** count per status (7 statuses). Clicking a status opens Applications filtered by it.
3. **Upcoming interviews:** date/time, job, company, round — soonest first. Empty: "None scheduled".
4. **Skills to learn:** most frequently *missing* skills across analyzed jobs (skill + number of jobs).
5. **"Discover jobs now" button** → runs discovery; show a result summary (fetched / relevant / new / analyzed, any errors, priority matches as links to job detail).
6. **AI observability panel (can be its own tab/page):** per-task table — calls, input tokens, output tokens, avg latency (ms), errors, estimated cost. Optional recent-runs list.
7. **Top matches** (optional enhancement): `GET /jobs?sort=score&limit=5`.

## API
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
