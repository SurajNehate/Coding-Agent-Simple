"""MCP server entrypoint for Claude Desktop (stdio transport)."""
import os
from typing import Any, Dict

from src.interfaces.common.bootstrap import create_container

try:
    from mcp.server.fastmcp import FastMCP
except Exception as e:
    raise RuntimeError(
        "MCP package not installed. Install requirements and ensure `mcp` is available."
    ) from e


mcp = FastMCP("coding-agent-mcp")
container = create_container()


@mcp.tool()
def run_task(
    task: str,
    provider: str = "openai",
    max_iters: int = 10,
    use_rag: bool = False,
) -> Dict[str, Any]:
    """Run the coding agent task and return final response with token stats."""
    result = container.run_agent_task(
        task=task,
        provider=provider or container.config.default_llm_provider,
        max_iters=max_iters,
        use_rag=use_rag,
    )

    return {
        "response": result.response,
        "provider": provider,
        "duration_sec": result.duration_sec,
        "tool_calls": result.tool_calls,
        "token_usage": result.token_usage,
        "rag_status": result.rag_status,
        "rag_message": result.rag_message,
        "route": result.route,
        "route_reason": result.route_reason,
    }


@mcp.tool()
def init_rag(docs_dir: str = "data/documents") -> Dict[str, Any]:
    """Load and index documents into the active vector backend."""
    if not os.path.isdir(docs_dir):
        return {"ok": False, "error": f"Directory not found: {docs_dir}"}

    result = container.init_rag_documents(docs_dir)
    return {
        "ok": True,
        "docs_loaded": result["docs_loaded"],
        "chunks_added": result["chunks_added"],
        "stats": result["stats"],
    }


@mcp.tool()
def rag_query(query: str, k: int = 3, max_chars: int = 1200) -> Dict[str, Any]:
    """Retrieve RAG context for a query."""
    return container.query_rag_context(query=query, k=k, max_chars=max_chars)


@mcp.tool()
def storage_status() -> Dict[str, Any]:
    """Return memory/vector backend status."""
    return container.get_storage_status()


def run_mcp() -> None:
    """Start MCP server over stdio (Claude Desktop compatible)."""
    mcp.run(transport="stdio")
