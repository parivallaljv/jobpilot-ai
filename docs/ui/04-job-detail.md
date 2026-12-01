# Job detail (the core screen)

**Purpose:** understand fit, then prepare and practice. Sections appear progressively: Job → Analysis → Tracking → Drafts → Practice.

## 1. Header
Title, company, location, work mode, salary/experience if known, link to the original posting. Actions: **Analyze**, **Shortlist**, **Prepare application**.

## 2. Match analysis (after Analyze)
- Big score (0–100) + recommendation band + AI explanation paragraph.
- **Matched** vs **missing** skills (chips). Missing skills can be linked to "skills to learn".
- **Score breakdown**: six bars `skills 40, experience 20, role 15, location_mode 10, responsibilities 10, preferred 5` — each `{ratio 0–1, points, max}`; show points/max. The score is computed by code, not the AI; the explanation is AI text.
- "Re-check" (cheap; cached) vs "Force fresh analysis" (re-runs the AI). Show a "cached result" hint when `cached: true`.
- Collapsible full job description.

## 3. Tracking
- If no application: **Shortlist** button. If tracked: status pill (links to Applications).

## 4. Application drafts (after Prepare)
Requires the job to be analyzed first (`422 "Analyze the job first"`).
- Tailored summary, resume bullets, cover letter, recruiter message — each with **copy** button; clearly labelled AI draft.
- **Fact-check warnings** (`warnings[]`): prominent banner listing unsupported claims (e.g. "Claims skill not in profile: Terraform"). When `validated` is false, **Approve is disabled** and the user is told to Regenerate or edit.
- States: `approved: false` → "Needs your review"; `approved: true` → "Approved ✔".
- Buttons: **Approve drafts**, **Regenerate** (replaces drafts; confirm first).
- **Interview questions** by category: technical (10), resume_based (5), jd_based (5), system_design (3), scenario (2).

## 5. Interview practice
- Start → shows question "n of total · category"; textarea for the answer; **Evaluate**; **Next question**.
- Feedback: score /10, strengths, improvements, key points of an ideal answer.

## API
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

## Rules
- Preparing drafts also shortlists the job automatically.
- Drafts are never sent anywhere; the user copies them out.
