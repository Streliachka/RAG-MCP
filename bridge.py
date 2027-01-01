
import asyncio
import logging
from contextlib import AsyncExitStack, asynccontextmanager
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from starlette.applications import Starlette
from starlette.middleware.cors import CORSMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

PROJECT_DIR = Path(__file__).resolve().parent
PYTHON = PROJECT_DIR / ".venv" / "Scripts" / "python.exe"
SERVER = PROJECT_DIR / "server.py"

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("rag-bridge")

# & "E:\AI_Lab\RAG-MCP\.venv\Scripts\python.exe" -m uvicorn bridge:app --app-dir "E:\AI_Lab\RAG-MCP" --host 127.0.0.1 --port 8765

@asynccontextmanager
async def lifespan(app):
    async with AsyncExitStack() as stack:
        params = StdioServerParameters(
            command=str(PYTHON),
            args=[str(SERVER)],
            cwd=str(PROJECT_DIR),
        )

        read, write = await stack.enter_async_context(stdio_client(params))
        session = await stack.enter_async_context(ClientSession(read, write))

        await session.initialize()

        tools = await session.list_tools()
        tool_names = [tool.name for tool in tools.tools]

        if "search_knowledge" not in tool_names:
            raise RuntimeError("MCP tool search_knowledge was not found")

        app.state.mcp_session = session
        app.state.mcp_lock = asyncio.Lock()

        logger.info("Connected to RAG-MCP. Tools: %s", tool_names)

        yield


async def health(request: Request):
    return JSONResponse({"status": "ok"})


async def search(request: Request):
    try:
        data = await request.json()
    except Exception:
        return JSONResponse({"error": "Invalid JSON"}, status_code=400)

    query = data.get("query", "")
    limit = data.get("limit", 5)

    if not isinstance(query, str) or not query.strip():
        return JSONResponse(
            {"error": "query must not be empty"},
            status_code=400,
        )

    if isinstance(limit, bool) or not isinstance(limit, int) or limit <= 0:
        return JSONResponse(
            {"error": "limit must be a positive integer"},
            status_code=400,
        )

    if limit > 10:
        return JSONResponse(
            {"error": "limit cannot exceed 10"},
            status_code=400,
        )

    try:
        async with request.app.state.mcp_lock:
            result = await request.app.state.mcp_session.call_tool(
                "search_knowledge",
                {"query": query.strip(), "limit": limit},
            )

        if result.isError:
            return JSONResponse(
                {"error": "MCP tool returned an error"},
                status_code=502,
            )

        text_parts = [
            item.text
            for item in result.content
            if hasattr(item, "text")
        ]

        return JSONResponse({
            "query": query.strip(),
            "results": "\n".join(text_parts),
        })

    except Exception:
        logger.exception("RAG search failed")
        return JSONResponse(
            {"error": "RAG search failed"},
            status_code=502,
        )


app = Starlette(
    routes=[
        Route("/health", health, methods=["GET"]),
        Route("/search", search, methods=["POST"]),
    ],
    lifespan=lifespan,
)

app = CORSMiddleware(
    app,
    allow_origins=[
        "http://localhost:8000",
        "http://127.0.0.1:8000",
    ],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)
