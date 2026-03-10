"""Web search tool with pluggable backends (direct + MCP HTTP)."""

import os

from langchain_core.tools import tool

from src.core.tools.search_backends import create_search_backend


@tool
def web_search(query: str, max_results: int = 5) -> str:
    """
    Search the web and return compact results.

    Backends:
    - tavily_direct (default): Tavily REST API
    - mcp_http: Generic MCP-over-HTTP `tools/call` style backend

    Compatibility aliases:
    - WEB_SEARCH_MODE=direct -> tavily_direct
    - WEB_SEARCH_MODE=mcp -> mcp_http
    """
    if not query.strip():
        return "Error: query cannot be empty."

    max_results = max(1, min(max_results, 10))
    mode_alias = os.getenv("WEB_SEARCH_MODE", "").strip().lower()
    backend_kind = os.getenv("WEB_SEARCH_BACKEND", "").strip().lower()
    if not backend_kind:
        if mode_alias == "mcp":
            backend_kind = "mcp_http"
        else:
            backend_kind = "tavily_direct"

    primary_backend = create_search_backend(backend_kind)
    primary_output = primary_backend.search(query, max_results)
    if not str(primary_output).lower().startswith("error:"):
        return primary_output or f"No web results found for: {query}"

    # Keep dev flow resilient: fallback to tavily_direct when non-direct backend fails.
    if backend_kind != "tavily_direct":
        fallback_output = create_search_backend("tavily_direct").search(query, max_results)
        if not str(fallback_output).lower().startswith("error:"):
            return fallback_output or f"No web results found for: {query}"
        return f"{primary_output} | Fallback tavily_direct also failed: {fallback_output}"

    return primary_output
