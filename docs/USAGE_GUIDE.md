# Usage Guide

## Runtime Modes

- UI: `python src/main.py ui`
- API: `python src/main.py api`
- CLI: `python src/main.py cli`
- MCP: `python src/main.py mcp`

## Common CLI Commands

### Run blocking task

```bash
python src/main.py cli run "Explain this repository structure" --use-rag
```

### Run streaming task

```bash
python src/main.py cli run "What is current date? use web search" --stream
```

Requires `ENABLE_STREAMING=true`.

### Initialize RAG docs

```bash
python src/main.py cli init-rag --docs-dir data/documents
```

## API Examples

### Get token

```bash
curl -X POST http://localhost:8000/api/v1/auth/token \
  -d "username=admin&password=admin"
```

### Blocking task

```bash
curl -X POST http://localhost:8000/api/v1/tasks \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{"task":"Summarize this project","user_id":"u1","provider":"openai"}'
```

### SSE streaming task

```bash
curl -N -X POST http://localhost:8000/api/v1/tasks/stream \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{"task":"Write fibonacci in python","user_id":"u1","provider":"openai","streaming":true}'
```

## Routing Notes

- casual chat -> chat route (no tools)
- factual/company style -> knowledge route
- coding prompt -> code route
- live/fresh-info markers (`today`, `latest`, `web search`, etc.) -> tooling route

Tooling route can use `web_search` and file/shell tools.

## LangGraph Studio Debug

1. Configure tracing/debug env in `.env`:

```env
LANGGRAPH_DEBUG=true
APP_PROFILE=learning
LANGSMITH_TRACING=true
LANGSMITH_ENDPOINT=https://api.smith.langchain.com
LANGSMITH_API_KEY=lsv2_...
LANGSMITH_PROJECT=Coding-Agent
LANGCHAIN_TRACING_V2=true
```

2. Install and run Studio:

```bash
pip install -U "langgraph-cli[inmem]"
langgraph dev --config langgraph.json
```

3. Open Studio URL and run with state:

```json
{
  "messages": [{"type": "human", "content": "Write fibonacci in python"}],
  "iterations": 0,
  "max_iterations": 6
}
```

Full guide: `docs/LANGGRAPH_DEBUG.md`.
