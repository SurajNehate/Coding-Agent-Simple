# AI Coding Agent

Production-oriented learning project for agentic coding workflows with clear layer segregation.

## Architecture

```text
src/
+-- application/                # Use-cases, config, DI container, provider registry
�   +-- config.py
�   +-- container.py
�   +-- provider_registry.py
�   +-- agent_use_case.py
�   +-- rag_use_case.py
�   +-- storage_use_case.py
�   +-- readiness_use_case.py
�   +-- use_cases.py            # Backward-compatible re-export shim
+-- core/                       # Agent graph + tool orchestration (interface-agnostic)
�   +-- agent/
�   +-- logic/
�   +-- tools/
+-- infrastructure/             # Concrete integrations (DB, vector, sandbox, observability)
�   +-- persistence/
�   +-- rag/
�   +-- sandbox/
�   +-- observability/
+-- interfaces/                 # Adapters (UI/API/CLI/MCP)
    +-- ui/
    +-- api/
    +-- cli/
    +-- mcp/
    +-- common/                 # shared bootstrap/models
```

## Runtime Modes

| Mode | Command | Use |
| --- | --- | --- |
| UI | `python src/main.py ui` | Streamlit chat/debug UI. Single-process local run. |
| API | `python src/main.py api` | FastAPI service (JWT auth, request IDs, readiness, rate limit). |
| CLI | `python src/main.py cli` | Headless commands (`run`, `init-rag`, `ui`). |
| MCP | `python src/main.py mcp` | MCP stdio server for Claude Desktop and other MCP clients. |

## Setup

### Prerequisites
- Python 3.12+
- Docker Desktop (required for sandbox execution tools)
- At least one LLM API key (`OPENAI_API_KEY` or other provider key)

### Install

Using `uv`:
```bash
uv sync
```

Using `pip`:
```bash
python -m venv .venv
. .venv/Scripts/activate
uv add -r requirements.txt
```

### Environment
```bash
copy .env.example .env
```

Recommended minimum `.env` values:
```env
APP_PROFILE=learning
DEFAULT_LLM_PROVIDER=openai
OPENAI_API_KEY=...
DATABASE_URL=sqlite:///data/conversations.db
QDRANT_URL=
RATE_LIMIT_ENABLED=true
```

Notes:
- If `QDRANT_URL` is empty/unreachable, vector store falls back to Chroma in-memory (process-local).
- Memory persistence defaults to SQLite (`data/conversations.db`) unless you point `DATABASE_URL` to PostgreSQL.

## Quick Start

### 1) UI only (fastest local)
```bash
python src/main.py ui
```
Open `http://localhost:8501`.

### 2) API with Docker dependencies
```bash
docker-compose up -d postgres qdrant
python src/main.py api
```
API: `http://localhost:8000`

### 3) Initialize RAG documents
```bash
python src/main.py cli init-rag --docs-dir data/documents
```
Run this especially when using Chroma fallback so vectors are loaded in current process.

### 4) CLI task run
```bash
python src/main.py cli run "explain this project structure" --use-rag
python src/main.py cli run "what is current date? use web search" --stream
```

### 5) MCP server
```bash
python src/main.py mcp
```

## Tooling Surface

### Generator tools
- `list_dir`
- `read_file`
- `write_file`
- `run_command`
- `get_project_context`
- `search_in_files`
- `git_operations`
- `find_and_replace`
- `web_search` (Tavily)

### Executor tools
- `execute_python_code`
- `test_python_code`
- `execute_shell_command`
- `execute_javascript_code`
- `execute_java_code`
- `check_sandbox_status`

## API Operational Features

- JWT auth token endpoint: `/api/v1/auth/token`
- Health endpoint: `/api/v1/health`
- Readiness endpoint: `/api/v1/ready` (memory/vector/sandbox dependency details)
- Streaming endpoint (SSE): `/api/v1/tasks/stream` (requires `streaming=true` and `ENABLE_STREAMING=true`)
- Request validation on task payload
- Structured request/audit logs with request/session IDs
- In-memory per-path rate limiting (`RATE_LIMIT_*`)
- Prometheus metrics endpoint: `/api/v1/metrics`

## Token Usage (Approx)

Rules of thumb:
- 1 token is approximately 4 chars (English)
- Real usage varies by provider/model/tool calling

Approximate ranges in this project:

| Scenario | Typical tokens | Why |
| --- | --- | --- |
| Casual chat (no tools, short history) | 150-700 | Direct chat path, fewer calls |
| Simple coding answer (no file edits/tools) | 250-1200 | Direct code route |
| Tooling task (read/search/write + run) | 1200-5000+ | Multi-step tool loop + retries |
| RAG-enabled answer | +150 to +600 over baseline | Added retrieval context |

Main controls:
- UI history window and truncation (`MAX_HISTORY_MESSAGES`, `MAX_MESSAGE_CHARS`, `RAG_MAX_CHARS`)
- Max loop depth (`MAX_ITERATIONS`, request `max_iterations`)
- Route type (chat/knowledge/code/tooling)

Detailed guidance: `Token.md`.

## Claude Desktop MCP Setup

Windows config path:
`%APPDATA%\Claude\claude_desktop_config.json`

Example:
```json
{
  "mcpServers": {
    "coding-agent": {
      "command": "C:\\AIML\\POC\\Coding-Agent-main\\.venv\\Scripts\\python.exe",
      "args": ["C:\\AIML\\POC\\Coding-Agent-main\\src\\main.py", "mcp"],
      "cwd": "C:\\AIML\\POC\\Coding-Agent-main"
    }
  }
}
```

## Web Search Setup (Tavily)

Set in `.env`:
```env
TAVILY_API_KEY=tvly-...
WEB_SEARCH_BACKEND=tavily_direct
# Optional compatibility alias:
# WEB_SEARCH_MODE=direct
```

Mode notes:
- `tavily_direct` (default): use Tavily REST API (most stable)
- `mcp_http`: generic MCP-over-HTTP adapter (`tools/call` style)

For `mcp_http`, configure:
```env
MCP_SEARCH_URL=https://mcp.tavily.com/mcp/?tavilyApiKey=tvly-...
MCP_SEARCH_TOOL_NAME=tavily_search
MCP_SEARCH_QUERY_ARG=query
MCP_SEARCH_MAX_RESULTS_ARG=max_results
MCP_SEARCH_HEADERS_JSON=
```

Routing note:
- Live/fresh-info prompts such as `current date`, `current time`, `today`, `latest`, `news`, `web search`, or `look up` are routed to `tooling` with reason `live_web_lookup_markers`, so `web_search` can be used.

## Refactor Status

Recent architecture refactors (SOLID + learner-friendly):

- R1 complete:
  - prompts moved to `src/core/agent/prompts.py`
  - routing moved to `src/core/agent/routing_policy.py`
  - unified application facade via `src/application/agent_service.py`
- R2 complete:
  - token parsing extracted to `src/core/agent/token_usage_resolver.py`
- R3 in progress:
  - API/CLI/UI now use centralized task param resolution in `AppContainer`
  - shared params model in `src/application/task_dto.py`

## Documentation

For detailed guides and plans, see:

- `docs/README.md` (docs index)
- `docs/HLD.md`
- `docs/LLD.md`
- `docs/DIAGRAMS.md`
- `docs/LEARNING_PATH.md`
- `docs/SHOWCASE_SCRIPT.md`
- `docs/ARCHITECTURE_SOURCE_MAP.md`
- `docs/SETUP_GUIDE.md`
- `docs/USAGE_GUIDE.md`
- `docs/LANGGRAPH_DEBUG.md`
- `docs/USECASE_BEHAVIOR_GUIDE.md`
- `docs/API.md`
- `docs/DEPLOYMENT.md`
- `docs/PRODUCTION_HARDENING_PLAN.md`
- `docs/PHASE4_PLAN.md`
- `docs/PHASE4_CHECKLIST.md`

## License

MIT
