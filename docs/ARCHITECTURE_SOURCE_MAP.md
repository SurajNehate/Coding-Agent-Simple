# Architecture Source Map (Reverse-Engineered)

This map links architecture concepts to concrete source files.

## Entry Points

- Unified launcher: `src/main.py`
- LangGraph Studio config: `langgraph.json`
- UI: `src/interfaces/ui/app.py`
- API: `src/interfaces/api/main.py`
- CLI: `src/interfaces/cli/main.py`
- MCP: `src/interfaces/mcp/server.py`

## Shared Interface Bootstrap

- Container factory: `src/interfaces/common/bootstrap.py`
- Shared response models: `src/interfaces/common/response_models.py`

## Application Layer

- Container/wiring: `src/application/container.py`
- Runtime config: `src/application/config.py`
- Provider binding: `src/application/provider_registry.py`
- Unified service facade: `src/application/agent_service.py`
- Execution use-case: `src/application/agent_use_case.py`
- Execution strategy abstraction: `src/application/contracts.py`
- Execution strategy implementations: `src/application/execution_backend.py`
- Safety envelope: `src/application/safety_envelope.py`
- Task DTO: `src/application/task_dto.py`
- RAG use-cases: `src/application/rag_use_case.py`
- Storage status: `src/application/storage_use_case.py`
- Readiness status: `src/application/readiness_use_case.py`

## Core Layer

- Graph orchestration: `src/core/agent/graph.py`
- Agent state: `src/core/agent/state.py`
- Routing policy: `src/core/agent/routing_policy.py`
- Prompts: `src/core/agent/prompts.py`
- Token usage resolver: `src/core/agent/token_usage_resolver.py`
- LLM provider adapter: `src/core/logic/llm.py`

Tool modules:
- `src/core/tools/filesystem.py`
- `src/core/tools/terminal.py`
- `src/core/tools/search.py`
- `src/core/tools/sandbox.py`
- `src/core/tools/web_search.py`
- `src/core/tools/search_backends.py`

## Infrastructure Layer

- Persistence (SQLAlchemy): `src/infrastructure/persistence/postgres.py`
- Vector/RAG backends: `src/infrastructure/rag/vector_store.py`
- Sandbox manager: `src/infrastructure/sandbox/docker_manager.py`
- Metrics/logging: `src/infrastructure/observability/metrics.py`
- Tracing: `src/infrastructure/observability/tracing.py`
- Security guardrails: `src/infrastructure/security/guardrails.py`

## Runtime-Specific Flow Anchors

- API blocking endpoint: `src/interfaces/api/main.py` -> `/api/v1/tasks`
- API SSE endpoint: `src/interfaces/api/main.py` -> `/api/v1/tasks/stream`
- CLI run command: `src/interfaces/cli/main.py` -> `run(...)`
- UI streaming toggle branch: `src/interfaces/ui/app.py`
- MCP tool run path: `src/interfaces/mcp/server.py` -> `run_task(...)`
