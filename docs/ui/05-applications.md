# Applications (tracker)

**Purpose:** manual pipeline management so nothing is lost; the app never auto-applies.

## Elements
- **Board or grouped list** by status: discovered, shortlisted, applied, assessment, interview, offer, rejected (drag-and-drop or status dropdown).
- **Card:** job title, company, score badge, applied date, follow-up date (highlight overdue), notes preview, interview count, "has drafts" indicator. Click → job detail.
- **Edit:** status, notes (recruiter, salary, comments), follow-up date.
- **Add interview:** round name, date/time (optional), notes. List scheduled interviews on the card.
- Filter by status; empty state points to Jobs → Shortlist.

## API
- `GET /applications?status=` → `[{ "id","job_id","title","company","status","match_score","applied_at","follow_up_at","notes","interviews":[{"round","at","notes"}],"has_drafts" }]`
- `PATCH /applications/{id}` `{ status?, notes?, follow_up_at? }` → application. Invalid status → `422`.
- `POST /applications/{id}/interviews` `{ round, at?, notes? }` → application.
- `POST /jobs/{id}/save` → creates an application (status `shortlisted`); idempotent.

## Rules
- Setting `applied` stamps `applied_at` automatically.
- Adding an interview moves `shortlisted/applied/assessment` → `interview` automatically.
- Status history is kept server-side; conversion stats use it, so moving a card backwards never loses data.
- Follow-up reminders: due ones are counted on the dashboard (and sent to Telegram if configured).
