# Architecture

## Layered Structure

```text
src/
+-- application/                # Use-cases, config, contracts, container
|   +-- agent_service.py        # unified run/submit/stream facade
|   +-- task_dto.py             # shared task execution params
+-- core/                       # Agent graph, routing, tools, LLM orchestration
|   +-- agent/
|       +-- prompts.py          # prompt definitions
|       +-- routing_policy.py   # intent routing policy
|       +-- token_usage_resolver.py  # provider-agnostic token parsing
+-- infrastructure/             # DB/vector/sandbox/observability/security implementations
+-- interfaces/                 # UI/API/CLI/MCP adapters
```

## Key Principles

- Interface adapters are thin.
- Business orchestration lives in application use-cases.
- Core agent logic stays interface-agnostic.
- Infrastructure is replaceable behind contracts.

## Current Execution Flow

1. Interface receives request (`api`, `cli`, `ui`, or `mcp`).
2. `create_container()` builds `AppContainer` from env.
3. Container routes through execution backend and safety envelope.
4. Agent run executes (blocking or streaming path).
5. Result + metrics/logs are emitted.

## Execution Modes

Configured by `EXECUTION_MODE`:

- `sync` (default): blocking execution
- `background_stub`: fire-and-poll stub mode for learning

## Streaming

- Blocking API: `POST /api/v1/tasks`
- SSE API: `POST /api/v1/tasks/stream` (`streaming=true`, `ENABLE_STREAMING=true`)

## Observability

- Structured logs (request/task/audit)
- Prometheus metrics (`/api/v1/metrics`)
- Readiness checks (`/api/v1/ready`)
