# Profile, resume & preferences

**Purpose:** the central context for matching and drafts. Accuracy here limits everything else.

## Elements
1. **Resume upload** (PDF ≤ 5 MB): drag-drop; progress "Extracting profile…" (can take a minute). Result says whether the resume was **reused** (identical file → no AI call). Show "resume ingested" status and the profile **version** number.
2. **Review & edit extracted profile** (AI output may be wrong — make correction easy):
   - name, summary, total years of experience
   - skills (tag input)
   - experience entries (company, title, start, end, highlight bullets) — add/remove/reorder
   - projects (name, description, skills) — add/remove
   - education (institution, degree, year)
3. **Job preferences:** preferred roles, preferred locations, work modes (onsite/hybrid/remote multi-select), minimum salary.
4. **Save** with dirty-state indicator. A save that changes content bumps the version, which invalidates cached analyses (tell the user their old scores will be recomputed on next check).

## API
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
## Rules
- Until a resume/profile exists, analysis and drafts produce poor results — the dashboard and jobs page should nudge the user here first.
