# MCP Tools Integration Guide

This guide explains how to add and use MCP tool backends in this project with minimal code changes.

## Current Design

Web search uses a pluggable backend layer:

- `src/core/tools/search_backends.py`
- `src/core/tools/web_search.py`

Default backend is direct Tavily REST (`tavily_direct`), with optional generic MCP-over-HTTP (`mcp_http`).

## Quick Start (Tavily MCP Endpoint)

Set in `.env`:

```env
WEB_SEARCH_BACKEND=mcp_http
MCP_SEARCH_URL=https://mcp.tavily.com/mcp/?tavilyApiKey=tvly-...
MCP_SEARCH_TOOL_NAME=tavily_search
MCP_SEARCH_QUERY_ARG=query
MCP_SEARCH_MAX_RESULTS_ARG=max_results
MCP_SEARCH_HEADERS_JSON=
```

Notes:
- Keep `TAVILY_API_KEY` set as fallback.
- If MCP call fails, tool auto-falls back to `tavily_direct`.

## Add a New MCP Server (5 Steps)

1. Configure endpoint and tool schema in `.env`:
- `MCP_SEARCH_URL`
- `MCP_SEARCH_TOOL_NAME`
- argument names (`MCP_SEARCH_QUERY_ARG`, `MCP_SEARCH_MAX_RESULTS_ARG`)
- optional headers (`MCP_SEARCH_HEADERS_JSON`)

2. Set backend:
- `WEB_SEARCH_BACKEND=mcp_http`

3. Restart app (`ui` / `api` / `cli`).

4. Test query:
- “what is today’s date? use web search”

5. If response shape differs, add a small custom adapter class in:
- `src/core/tools/search_backends.py`

## When to Add a Custom Adapter

Use a custom adapter when MCP server:
- uses non-JSON-RPC transport/shape,
- returns non-standard result format,
- needs special auth handshake.

Keep adapter small and isolated. Do not modify routing logic for backend-specific behavior.

## Best Practices

- Keep one stable default backend (`tavily_direct`) for reliability.
- Use MCP backend as opt-in via env config.
- Preserve fallback behavior to avoid breaking user flow.
- Keep tool interface unchanged (`web_search(query, max_results)`).

## Next Phase (Roadmap)

If you want to support not only search MCP servers but any MCP tool type in future, use this incremental roadmap.

### Phase A: Keep Search-Focused (Low Complexity)

- Continue with current `mcp_http` search backend.
- Add one adapter at a time for search providers with different response shapes.
- Keep fallback to `tavily_direct`.

When to stop here:
- Your main need is web/news/live lookup.

### Phase B: Multi-Tool MCP (Medium Complexity)

- Add a generic MCP client layer (still one transport, e.g. HTTP).
- Introduce tool registry mapping:
  - internal tool name -> MCP server tool name + arg mapping.
- Normalize responses into common result models (text/json/error).

When to move here:
- You need 2-3 external MCP tools beyond search.

### Phase C: Universal MCP Layer (High Complexity)

- Support multiple transports:
  - stdio
  - HTTP
  - SSE/websocket (if required by target servers)
- Add dynamic tool discovery and schema validation.
- Add auth strategies per server (header/token/query/env).
- Add robust retry, timeout, circuit-breaker, and observability around MCP calls.

When to move here:
- You want platform-level MCP integration with many heterogeneous servers.

### Complexity Guidance

- Low: minimal risk, best for learning.
- Medium: good balance for practical projects.
- High: powerful but can over-engineer early.

Recommended path for this project:
1. Stay in Phase A now.
2. Move to Phase B only when a second non-search MCP tool is actually needed.
3. Defer Phase C until production-scale integration needs appear.
