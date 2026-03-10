"""Search backend abstractions (direct + MCP) for developer-friendly extension."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import List, Protocol

import httpx


class SearchBackend(Protocol):
    """Minimal contract so tool layer depends on abstraction, not implementation."""

    def search(self, query: str, max_results: int) -> str:
        ...


def format_results(results: list, max_results: int) -> str:
    """Consistent formatting across backends."""
    items = results[:max_results]
    if not items:
        return ""
    lines: List[str] = []
    for i, item in enumerate(items, start=1):
        title = item.get("title", "(no title)")
        url = item.get("url", "")
        content = (item.get("content") or "").strip().replace("\n", " ")
        if len(content) > 220:
            content = content[:220] + "..."
        lines.append(f"{i}. {title}\nURL: {url}\nSnippet: {content}")
    return "\n\n".join(lines)


@dataclass
class TavilyDirectBackend:
    """Stable default path using Tavily REST API."""

    api_key: str

    def search(self, query: str, max_results: int) -> str:
        if not self.api_key:
            return "Error: TAVILY_API_KEY is not set."
        endpoint = "https://api.tavily.com/search"
        payload = {
            "api_key": self.api_key,
            "query": query,
            "search_depth": "basic",
            "max_results": max_results,
            "include_answer": False,
            "include_raw_content": False,
        }
        try:
            with httpx.Client(timeout=15.0, follow_redirects=True) as client:
                response = client.post(endpoint, json=payload)
                response.raise_for_status()
                data = response.json()
        except Exception as e:
            return f"Error: Tavily web search failed. {e}"
        results = data.get("results", [])
        if not results:
            return ""
        return format_results(results, max_results=max_results)


@dataclass
class GenericMCPHttpSearchBackend:
    """
    Generic HTTP JSON-RPC MCP backend.

    This is intentionally configurable through env vars so new MCP servers can be
    integrated without code changes (when they expose compatible `tools/call` style API).
    """

    url: str
    tool_name: str
    query_arg: str
    max_results_arg: str
    headers: dict[str, str]

    def search(self, query: str, max_results: int) -> str:
        if not self.url:
            return "Error: MCP_SEARCH_URL is not set."
        params = {
            self.query_arg: query,
            self.max_results_arg: max_results,
        }
        request_body = {
            "jsonrpc": "2.0",
            "id": "1",
            "method": "tools/call",
            "params": {
                "name": self.tool_name,
                "arguments": params,
            },
        }
        try:
            with httpx.Client(timeout=20.0, follow_redirects=True, headers=self.headers) as client:
                response = client.post(self.url, json=request_body)
                response.raise_for_status()
                data = response.json()
        except Exception as e:
            return f"Error: MCP search failed. {e}"

        # Common MCP content shape.
        result = data.get("result", {}) if isinstance(data, dict) else {}
        content = result.get("content", []) if isinstance(result, dict) else []
        if isinstance(content, list):
            for item in content:
                if isinstance(item, dict) and item.get("text"):
                    return str(item["text"])

        # Common custom list shape.
        if isinstance(result, dict) and isinstance(result.get("results"), list):
            formatted = format_results(result["results"], max_results=max_results)
            return formatted or ""

        return "Error: MCP search returned an unrecognized response format."


def create_search_backend(kind: str) -> SearchBackend:
    """
    Backend factory.

    Supported values:
    - tavily_direct (default)
    - mcp_http
    """
    normalized = (kind or "tavily_direct").strip().lower()
    if normalized == "mcp_http":
        headers_raw = os.getenv("MCP_SEARCH_HEADERS_JSON", "").strip()
        headers: dict[str, str] = {}
        if headers_raw:
            try:
                parsed = json.loads(headers_raw)
                if isinstance(parsed, dict):
                    headers = {str(k): str(v) for k, v in parsed.items()}
            except Exception:
                # Keep this forgiving for learning mode.
                headers = {}
        return GenericMCPHttpSearchBackend(
            url=os.getenv("MCP_SEARCH_URL", "").strip(),
            tool_name=os.getenv("MCP_SEARCH_TOOL_NAME", "tavily_search").strip(),
            query_arg=os.getenv("MCP_SEARCH_QUERY_ARG", "query").strip(),
            max_results_arg=os.getenv("MCP_SEARCH_MAX_RESULTS_ARG", "max_results").strip(),
            headers=headers,
        )

    return TavilyDirectBackend(api_key=os.getenv("TAVILY_API_KEY", "").strip())
