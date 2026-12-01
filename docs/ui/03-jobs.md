# Jobs (list, add, discover)

**Purpose:** collect jobs from three entry points, then browse/filter/sort them by fit.

## Elements
1. **Add job** — three modes:
   - *Paste JD text* (AI extracts title/company/location/mode/experience/salary).
   - *Import URL* (page fetched + AI extraction).
   - *Manual form* (title, company, description required; others optional).
   Result message: "Added" or "Already tracked" (duplicate → link to the existing job). Show extraction failures verbatim (e.g. "page needs JavaScript; paste the JD text instead").
2. **Discover** — button/search box: optional keyword → fetch from the configured source, filter by relevance, dedupe, analyze new jobs. Shows the same summary as the dashboard.
3. **Filters:** free text, title, company, location, work mode, "my experience (years)" (hides jobs requiring more), min salary, discovered since, min score. **Sort:** newest | best match. Pagination (`limit` ≤ 200, `offset`).
4. **Job row/card:** title, company, location, work mode, source, discovered date, **score badge with recommendation band** or "not analyzed", matched/missing skill chips (if analyzed). Click → job detail. Delete action with confirmation.

## API
- `POST /jobs` `{title, company, description(≥20 chars), location?, work_mode?, source_url?, experience_min?, salary_min?, posted_at?}`
- `POST /jobs/from-text` `{description(≥50 chars), source_url?}`
- `POST /jobs/import-url` `{url}` — http(s) public URLs only; private/localhost rejected (`422`).
  All three → `{ "job": Job, "duplicate": boolean }`.
- `POST /jobs/search` `{ "query"?: string }` → discovery summary (see dashboard).
- `GET /jobs?q=&title=&company=&location=&work_mode=&max_experience=&min_salary=&since=&min_score=&sort=newest|score&limit=&offset=` → `Job[]`
- `DELETE /jobs/{id}` → `204`

## Job object
```json
{ "id":"", "title":"", "company":"", "location":"", "work_mode":"", "description":"", "source_url":"", "source":"manual|url|remotive",
  "posted_at":null, "discovered_at":"", "salary_min":null, "experience_min":null,
  "required_skills":[], "matched_skills":[], "missing_skills":[],
  "match_score":null, "score_breakdown":{}, "requirements":{}, "recommendation":"", "match_explanation":"" }
```
## Notes
- Jobs from `source: "remotive"` must show a visible "via Remotive" link to `source_url` (source terms).
- Duplicates are detected by normalized company+title+location and by URL.
