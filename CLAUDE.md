
# JobPilot AI - Development Rules

## Stack
- Frontend: Next.js, TypeScript, Tailwind CSS
- Backend: Python, FastAPI
- Database: PostgreSQL
- Vector DB: ChromaDB
- AI: Gemini, LangChain, LangGraph
- MCP: Python MCP SDK

## Development Rules
- Inspect existing code before making changes.
- Do not rewrite working modules unnecessarily.
- Keep functions small and reusable.
- Use Pydantic for validation and structured LLM outputs.
- Use Python for deterministic business logic.
- Use LLMs only when language understanding or generation is needed.
- Reuse embeddings and cache repeated LLM requests.
- Never hardcode API keys.
- Add tests for important functionality.
- Handle API failures and invalid inputs gracefully.
- Avoid unnecessary dependencies.

## Token Efficiency
- Read only relevant files.
- Avoid repeatedly scanning the entire repository.
- Keep explanations concise.
- Do not generate unnecessary documentation.
- Implement one feature at a time.
- Summarize modified files and test results after each task.

## Workflow
1. Inspect
2. Plan briefly
3. Implement
4. Test
5. Report changes
