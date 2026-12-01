"""Chat workflow (LangGraph): classify -> RAG | MCP tool agent | direct LLM. Write tools pause for human confirmation."""
import time
from typing import Literal

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage, trim_messages
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode
from langgraph.types import Command, interrupt

from app.ai import rag
from app.ai.llm import log_run, model_name, run_structured, text_of
from app.ai.prompts import CHAT_SYSTEM, INTENT, RAG_ANSWER
from app.schemas.ai import Intent

WRITE_TOOLS = {"save_job", "update_application"}
HISTORY = 12


class ChatState(MessagesState):
    intent: str
    sources: list


def _last_human(state) -> str:
    return next(text_of(m) for m in reversed(state["messages"]) if isinstance(m, HumanMessage))


def _history(state):
    return trim_messages(state["messages"], max_tokens=HISTORY, token_counter=len, strategy="last", start_on="human")


def build_chat_graph(llm, tools: list, checkpointer):
    agent_llm = llm.bind_tools(tools) if tools else llm

    async def classify(state, config):
        db = config["configurable"]["db"]
        try:
            intent = run_structured(db, "intent", INTENT, {"message": _last_human(state)[:1000]}, Intent).intent
        except Exception:
            intent = "tools"  # safest default: the agent can still answer
        return {"intent": intent}

    async def profile_rag(state, config):
        db, q = config["configurable"]["db"], _last_human(state)
        chunks = rag.retrieve(q, k=5)
        ctx = "\n".join(f"[{i + 1}] ({c['section']}) {c['text']}" for i, c in enumerate(chunks)) or "(no profile content)"
        t0 = time.perf_counter()
        resp = await llm.ainvoke([HumanMessage(RAG_ANSWER.format(context=ctx, question=q))])
        log_run(db, "rag_answer", model_name(False), t0, usage=resp.usage_metadata)
        return {"messages": [AIMessage(content=text_of(resp))],
                "sources": [{"ref": i + 1, "section": c["section"], "relevance": c["relevance"], "text": c["text"][:200]}
                            for i, c in enumerate(chunks)]}

    async def general(state, config):
        db = config["configurable"]["db"]
        t0 = time.perf_counter()
        resp = await llm.ainvoke([SystemMessage(CHAT_SYSTEM), *_history(state)])
        log_run(db, "chat", model_name(False), t0, usage=resp.usage_metadata)
        return {"messages": [AIMessage(content=text_of(resp))], "sources": []}

    async def agent(state, config):
        db = config["configurable"]["db"]
        t0 = time.perf_counter()
        resp = await agent_llm.ainvoke([SystemMessage(CHAT_SYSTEM), *_history(state)])
        log_run(db, "chat", model_name(False), t0, usage=resp.usage_metadata)
        return {"messages": [resp], "sources": []}

    def after_agent(state) -> str:
        calls = getattr(state["messages"][-1], "tool_calls", None) or []
        if not calls:
            return END
        return "confirm" if any(c["name"] in WRITE_TOOLS for c in calls) else "tools"

    def confirm(state) -> Command[Literal["tools", "agent"]]:
        msg = state["messages"][-1]
        pending = [{"name": c["name"], "args": c["args"]} for c in msg.tool_calls if c["name"] in WRITE_TOOLS]
        if interrupt({"pending": pending}):
            calls = [{**c, "args": {**c["args"], "confirm": True}} if c["name"] in WRITE_TOOLS else c for c in msg.tool_calls]
            return Command(goto="tools", update={"messages": [AIMessage(content=msg.content, tool_calls=calls, id=msg.id)]})
        declined = [ToolMessage("User declined this action.", tool_call_id=c["id"], name=c["name"]) for c in msg.tool_calls]
        return Command(goto="agent", update={"messages": declined})

    g = StateGraph(ChatState)
    g.add_node("classify", classify)
    g.add_node("profile_rag", profile_rag)
    g.add_node("general", general)
    g.add_node("agent", agent)
    g.add_node("confirm", confirm)
    g.add_node("tools", ToolNode(tools or []))
    g.add_edge(START, "classify")
    g.add_conditional_edges("classify", lambda s: {"profile": "profile_rag", "general": "general"}.get(s["intent"], "agent"))
    g.add_edge("profile_rag", END)
    g.add_edge("general", END)
    g.add_conditional_edges("agent", after_agent)
    g.add_edge("tools", "agent")
    return g.compile(checkpointer=checkpointer)


async def chat_turn(graph, db, thread_id: str, message: str | None = None, approve: bool | None = None) -> dict:
    """One user turn, or a resume after a confirmation prompt."""
    cfg = {"configurable": {"db": db, "thread_id": thread_id}, "recursion_limit": 12}
    payload = Command(resume=approve) if message is None else {"messages": [HumanMessage(message)]}
    out = await graph.ainvoke(payload, cfg)
    state = await graph.aget_state(cfg)
    pending = state.tasks[0].interrupts[0].value["pending"] if state.next and state.tasks and state.tasks[0].interrupts else None
    reply = next((text_of(m) for m in reversed(out["messages"]) if isinstance(m, AIMessage) and not m.tool_calls), "")
    return {"thread_id": thread_id, "reply": reply, "pending_confirmation": pending, "sources": out.get("sources", []) if not pending else []}
