import os
import sys
from contextlib import AsyncExitStack
from pathlib import Path

from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_mcp_adapters.tools import load_mcp_tools

SERVER = Path(__file__).resolve().parents[3] / "mcp_server" / "server.py"


async def start_mcp_tools(stack: AsyncExitStack) -> list:
    """Spawn the MCP server (stdio) once, keep the session open, and return its tools as LangChain tools."""
    client = MultiServerMCPClient({"jobpilot": {"command": sys.executable, "args": [str(SERVER)], "transport": "stdio", "env": dict(os.environ)}})
    session = await stack.enter_async_context(client.session("jobpilot"))
    return await load_mcp_tools(session)
