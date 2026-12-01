# JobPilot AI — UI feature spec (index)

Single-user personal app: find jobs, get an explainable match score, prepare fact-checked application drafts, practice interviews, track the pipeline. **The app never submits applications.**

| File | Screen |
|---|---|
| [01-auth.md](01-auth.md) | Login / session |
| [02-dashboard.md](02-dashboard.md) | Dashboard + AI observability |
| [03-jobs.md](03-jobs.md) | Jobs list, add job, discover |
| [04-job-detail.md](04-job-detail.md) | Job detail: analysis, drafts, interview practice |
| [05-applications.md](05-applications.md) | Application tracker |
| [06-assistant.md](06-assistant.md) | AI chat assistant |
| [07-profile.md](07-profile.md) | Profile, resume, preferences |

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
