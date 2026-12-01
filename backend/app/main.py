import logging
from contextlib import AsyncExitStack, asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from langgraph.checkpoint.memory import MemorySaver

from app.api import ai, applications, auth, automation, jobs, profile
from app.config import assert_safe_for_production, settings
from app.db import Base, engine

log = logging.getLogger("jobpilot")


@asynccontextmanager
async def lifespan(app: FastAPI):
    assert_safe_for_production()
    Base.metadata.create_all(engine)  # Alembic deferred: single-user app, schema still settling
    async with AsyncExitStack() as stack:
        app.state.chat_graph = None
        try:  # chat is optional: the rest of the API must still start if MCP/LLM is unavailable
            from app.ai.chat import build_chat_graph
            from app.ai.llm import get_llm
            from app.ai.mcp_client import start_mcp_tools

            tools = await start_mcp_tools(stack)
            app.state.chat_graph = build_chat_graph(get_llm(), tools, MemorySaver())
            log.info("chat ready with %d MCP tools", len(tools))
        except Exception:
            log.exception("chat graph unavailable")
        scheduler = None
        if settings.scheduler_enabled:
            from app.scheduler.jobs import build_scheduler

            scheduler = build_scheduler()
            scheduler.start()
        yield
        if scheduler:
            scheduler.shutdown(wait=False)


app = FastAPI(title="JobPilot AI", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware, allow_origins=[o.strip() for o in settings.cors_origins.split(",")], allow_methods=["*"], allow_headers=["*"]
)
for r in (auth.router, profile.router, jobs.router, ai.router, applications.router, automation.router):
    app.include_router(r)


@app.get("/health")
def health():
    return {"status": "ok"}
