# AI assistant (chat)

**Purpose:** one conversational interface that knows the user's profile, jobs and applications.

## Elements
- Message list (user/assistant), input box, send. Conversation continues via `thread_id` (keep it client-side; new thread = new chat).
- **Sources:** for answers about the user's own experience, show collapsible cited chunks `[1] (section) text…`.
- **Confirmation card:** when the assistant wants to change data (save a job, update an application) the API returns `pending_confirmation`. Show exactly what will happen (`name` + `args`) with **Approve** / **Decline**. The input is disabled until the user decides.
- Suggested prompts: "Find my best jobs today", "Why is this job a 65% match?", "Which skill should I improve?", "Show my upcoming interviews", "Find jobs requiring FastAPI and RAG", "Save my top three matching jobs", "What experience do I have with RAG?".
- Error states: `503` chat unavailable (AI/tool server not running), `502` AI failure (retry).

## API
- `POST /ai/chat` `{ "message": string(1–4000), "thread_id"?: string }` →
```json
{ "thread_id": "", "reply": "", "pending_confirmation": null,
  "sources": [{ "ref": 1, "section": "project", "relevance": 0.82, "text": "" }] }
```
  `pending_confirmation` = `null` or `[{ "name": "save_job", "args": { "job_id": "…" } }]`.
- `POST /ai/chat/confirm` `{ "thread_id", "approve": boolean }` → same shape as chat (the follow-up reply).

## How it routes (for UX expectations)
Profile/experience questions → answered from the resume knowledge base with citations. Job/application/stats questions → uses tools against the database. General career advice → direct answer. Read actions run immediately; **write actions always need approval**.
