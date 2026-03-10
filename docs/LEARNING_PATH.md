# Learning Path (Step-by-Step)

Use this path to understand the project end-to-end without getting lost.

## 0. Prerequisite Setup

1. Create and activate virtual environment.
2. Install dependencies from `requirements.txt` or `uv`.
3. Copy `.env.example` to `.env` and set at least one LLM API key.
4. Keep defaults initially:
   - `APP_PROFILE=learning`
   - `EXECUTION_MODE=sync`
   - `ENABLE_STREAMING=false`

## 1. Learn the Entry Modes

1. Run UI: `python src/main.py ui`
2. Run API: `python src/main.py api`
3. Run CLI: `python src/main.py cli --help`
4. Run MCP server: `python src/main.py mcp`

Goal:
- Understand that all modes are adapters around the same application core.

## 2. Learn Container and Config First

Read files in order:
1. `src/interfaces/common/bootstrap.py`
2. `src/application/container.py`
3. `src/application/config.py`
4. `src/application/provider_registry.py`

Goal:
- Understand where dependencies are created and how env values change behavior.

## 3. Learn Main Agent Execution Path

Read files in order:
1. `src/application/agent_service.py`
2. `src/application/safety_envelope.py`
3. `src/application/agent_use_case.py`
4. `src/core/agent/graph.py`
5. `src/core/agent/routing_policy.py`
6. `src/core/agent/prompts.py`

Goal:
- Understand run vs stream, route decisions, and graph transitions.

## 4. Learn Storage and RAG

Read files in order:
1. `src/infrastructure/persistence/postgres.py`
2. `src/infrastructure/rag/vector_store.py`
3. `src/application/rag_use_case.py`
4. `src/application/storage_use_case.py`
5. `src/application/readiness_use_case.py`

Goal:
- Understand DB/vector fallback behavior and readiness checks.

## 5. Learn Tooling Layer

Read files in order:
1. `src/core/tools/filesystem.py`
2. `src/core/tools/terminal.py`
3. `src/core/tools/search.py`
4. `src/core/tools/web_search.py`
5. `src/core/tools/search_backends.py`
6. `src/core/tools/sandbox.py`

Goal:
- Understand what the agent can do and where safety boundaries exist.

## 6. Learn Each Interface Adapter

Read files in order:
1. `src/interfaces/api/main.py`
2. `src/interfaces/cli/main.py`
3. `src/interfaces/ui/app.py`
4. `src/interfaces/mcp/server.py`

Goal:
- Understand input/output contracts and where business logic is intentionally absent.

## 7. Run Practical Exercises

1. Blocking CLI run:
   - `python src/main.py cli run "explain architecture" --use-rag`
2. Streaming CLI run:
   - set `ENABLE_STREAMING=true`
   - `python src/main.py cli run "write a python function for fibonacci" --stream`
3. RAG indexing:
   - `python src/main.py cli init-rag --docs-dir data/documents`
4. API test:
   - get token and hit `/api/v1/tasks`
5. UI test:
   - ask with and without RAG
   - enable t-SNE and inspect vector behavior

## 8. Learn Debug and Metrics

1. Open `/api/v1/health`
2. Open `/api/v1/ready`
3. Open `/api/v1/metrics`
4. Set `LANGGRAPH_DEBUG=true` with `APP_PROFILE=learning`
5. Observe structured logs for route, token, and failures

## 9. Safe Refactor Practice

Do these in sequence:
1. Add one new tool in `src/core/tools/`.
2. Register it in `GENERATOR_TOOLS` or `EXECUTOR_TOOLS`.
3. Add one route marker in `routing_policy.py`.
4. Validate behavior via CLI `run`.
5. Document config toggle in `.env.example`.

## 10. Final Understanding Check

You should now be able to answer:
1. Which files handle orchestration vs adapters?
2. Where does fallback happen for memory/vector/search?
3. How does streaming reach API/UI/CLI?
4. Which parts are production-ready and which are stubs?

If all four are clear, you have end-to-end understanding of the current architecture.

