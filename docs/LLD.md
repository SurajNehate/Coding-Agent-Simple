# Low Level Design (LLD)

This document maps concrete modules, classes, and method-level behavior.
It is reverse-engineered from current implementation.

## 1. Entry and Bootstrapping

### 1.1 Unified Entry

File: `src/main.py`

Behavior:
- Dispatches mode argument to UI/API/CLI/MCP launchers.
- UI/API launched as subprocesses.
- CLI/MCP loaded in-process.

### 1.2 Container Bootstrap

Files:
- `src/interfaces/common/bootstrap.py`
- `src/application/container.py`

Behavior:
- `create_container()` loads env and builds `AppContainer.from_env()`.
- `AppContainer` wires config, providers, execution backend, and agent service once.

### Startup Call Chain

```mermaid
flowchart LR
  MAIN[src/main.py] --> MODE{mode}
  MODE --> UI[src/interfaces/ui/app.py]
  MODE --> API[src/interfaces/api/main.py]
  MODE --> CLI[src/interfaces/cli/main.py]
  MODE --> MCP[src/interfaces/mcp/server.py]
  UI --> BOOT[create_container]
  API --> BOOT
  CLI --> BOOT
  MCP --> BOOT
  BOOT --> CTR[AppContainer.from_env]
```

## 2. Application Layer Details

### 2.1 Config

File: `src/application/config.py`

`AppConfig` resolves:
- Runtime profile and defaults (`APP_PROFILE`)
- Provider defaults (`DEFAULT_LLM_PROVIDER`)
- Execution mode (`EXECUTION_MODE`)
- Safety limits (`AGENT_TIMEOUT_SECONDS`, `AGENT_MAX_TOKENS`)
- API/security/rate-limit settings
- Debug gates (`LANGGRAPH_DEBUG`, profile-aware)

### 2.2 Provider Registry

File: `src/application/provider_registry.py`

`ProviderRegistry` binds:
- `memory` -> `memory_manager`
- `vector` -> `rag_system`

### 2.3 Task Param DTO

File: `src/application/task_dto.py`

`TaskExecutionParams`:
- `task`, `provider`, `max_iters`, `use_rag`

Used by API/CLI/UI to avoid duplicated default resolution logic.

### 2.4 Execution Backend Contract

Files:
- `src/application/contracts.py`
- `src/application/execution_backend.py`

Contract:
- `run(...)` blocking execution
- `submit(...)` non-blocking submission

Implementations:
- `SynchronousExecutionBackend`
- `BackgroundExecutionBackend` (stub: pending response for submit)

### 2.5 Safety Envelope

File: `src/application/safety_envelope.py`

`run_with_safety(...)`:
1. Runs backend in single-thread executor
2. Enforces timeout
3. Enforces token budget post-run
4. Emits timeout/budget metrics
5. Calls debug callbacks (`on_success`, `on_error`) if supplied

### 2.6 Agent Service Facade

File: `src/application/agent_service.py`

`ApplicationAgentService`:
- `run(...)` -> safety envelope + backend run
- `submit(...)` -> backend submit
- `astream(...)` -> streaming use-case (`astream_agent_task`)

### 2.7 Agent Use-Case

File: `src/application/agent_use_case.py`

Core functions:
- `run_agent_task(...)`:
  - route classification
  - optional RAG enrichment
  - graph stream loop
  - tool-call and failure counting
  - token/metrics summary
- `astream_agent_task(...)`:
  - emits `StreamChunk(meta)`
  - tooling route uses stable sync path then chunked response
  - non-tooling route uses model `astream` with fallback to `ainvoke`
  - emits `StreamChunk(done)` with usage metadata

### Application Layer Collaboration

```mermaid
classDiagram
  class AppContainer {
    +resolve_task_params()
    +run_task()
    +submit_task()
    +stream_task()
  }
  class ApplicationAgentService {
    +run()
    +submit()
    +astream()
  }
  class ExecutionBackend {
    <<interface>>
    +run()
    +submit()
  }
  class SynchronousExecutionBackend
  class BackgroundExecutionBackend
  class SafetyEnvelope {
    +run_with_safety()
  }
  class TaskExecutionParams

  AppContainer --> TaskExecutionParams
  AppContainer --> ApplicationAgentService
  ApplicationAgentService --> SafetyEnvelope
  ApplicationAgentService --> ExecutionBackend
  ExecutionBackend <|.. SynchronousExecutionBackend
  ExecutionBackend <|.. BackgroundExecutionBackend
```

## 3. Core Layer Details

### 3.1 Graph and Nodes

File: `src/core/agent/graph.py`

State:
- `AgentState` (from `src/core/agent/state.py`)

Nodes:
- `generator_node`
- `executor_node`
- `ToolNode(GENERATOR_TOOLS)`

Routing behavior in `generator_node`:
1. Detect last user message
2. Classify intent via `classify_user_intent`
3. Fast paths:
   - `chat` -> simple chat prompt
   - `knowledge`/`code` -> direct prompt path
   - `tooling` + live-web reason -> deterministic web-search-first path
4. Full coding path with bound tools + generator prompt

Executor behavior:
- Deterministic runtime execution (no executor LLM/tool loop)
- Selects runtime by detected language (python/js/java/shell)
- Sets `success` from execution result and retries capped by `execution_attempts`

Graph edges:
- `generator` -> `generator_tools` when tool call exists
- `generator` -> `executor` on `READY_FOR_EXECUTION` with execution gate
- `executor` -> `generator` on failed execution retry when attempts remain
- Ends on success, `execution_attempts >= 3`, or max iterations

### Graph Control Flow

```mermaid
flowchart TD
  START([START]) --> GEN[generator_node]
  GEN -->|tool_calls| GTOOLS[generator_tools]
  GTOOLS --> GEN
  GEN -->|READY_FOR_EXECUTION| EXE[executor_node]
  GEN -->|done/max_iters| END([END])
  EXE -->|success| END
  EXE -->|retry|trycheck{execution_attempts < 3?}
  trycheck -->|yes| GEN
  trycheck -->|no| END
```

### 3.2 Routing Policy

File: `src/core/agent/routing_policy.py`

Output tuple:
- route: `chat | knowledge | code | tooling`
- reason: marker explaining trigger

This policy is shared by sync/streaming paths.

### 3.3 Prompt Catalog

File: `src/core/agent/prompts.py`

Defines prompt constants used by generator/executor/direct routes.

### 3.4 Token Usage Resolver

Files:
- `src/core/agent/token_usage_resolver.py`
- `TokenUsageHandler` in `src/core/agent/graph.py`

Behavior:
- Parses provider usage metadata when available
- Falls back to char-based estimate when missing
- Tracks call count and model name

### 3.5 LLM Adapter

File: `src/core/logic/llm.py`

`get_llm(...)` resolves provider-specific chat model:
- OpenAI, Groq, Anthropic, Ollama
- Throws error for unsupported provider

Graph layer wraps this with callbacks (token tracker + optional Langfuse).

### 3.6 Tooling Modules

Files under `src/core/tools/`:
- `filesystem.py`: list/read/write/project context
- `terminal.py`: command execution
- `search.py`: in-repo text search/git/find-replace
- `sandbox.py`: Python/shell/JS/Java execution in sandbox manager
- `web_search.py`: backend-agnostic search tool
- `search_backends.py`: Tavily direct + generic MCP-HTTP backends

## 4. Infrastructure Layer Details

### 4.1 Memory Persistence

File: `src/infrastructure/persistence/postgres.py`

Models:
- `ConversationSession`
- `ConversationMessage`

`MemoryManager` supports:
- create session
- add/get messages
- list user sessions
- delete session
- summarize session

DB behavior:
- Uses `DATABASE_URL` when set
- If default postgres URL is used without explicit env, falls back to SQLite file

### 4.2 RAG Vector Store

File: `src/infrastructure/rag/vector_store.py`

`RAGSystem` behavior:
1. Build embedding model
2. Try Qdrant when `QDRANT_URL` set
3. On failure or missing URL, fallback to Chroma in-memory
4. Auto-seed docs from `data/documents` in fallback mode when collection empty

Operations:
- load documents from directory
- split and add chunks
- similarity search
- formatted context retrieval
- collection stats

### 4.3 Observability

File: `src/infrastructure/observability/metrics.py`

Metrics categories:
- request counts/duration
- llm calls/tokens/latency
- tool execution and tool failures
- RAG hit/miss/unavailable
- safety envelope timeout/budget events

Logging:
- `structlog` JSON output

### 4.4 Sandbox

File: `src/infrastructure/sandbox/docker_manager.py` (used by tool layer)

Provides sandbox execution status and constrained runtime for executor tools.

## 5. Interface Adapters

### 5.1 API

File: `src/interfaces/api/main.py`

Key routes:
- `POST /api/v1/auth/token`
- `POST /api/v1/tasks` (blocking)
- `POST /api/v1/tasks/submit` (fire-and-poll stub-aware)
- `POST /api/v1/tasks/stream` (SSE streaming)
- `GET /api/v1/health`
- `GET /api/v1/ready`
- `GET /api/v1/metrics`
- `GET /api/v1/sessions`

Middleware:
- request ID/user/session log context
- in-memory rate limiting

### 5.2 CLI

File: `src/interfaces/cli/main.py`

Commands:
- `run` (supports `--stream`)
- `init-rag`
- `ui`

### 5.3 UI

File: `src/interfaces/ui/app.py`

Responsibilities:
- Chat UI and execution log panel
- Persist/reload history via memory manager
- Token usage and cost estimate panel
- Optional t-SNE visualization for vectors
- Optional streaming path via app container

### 5.4 MCP

File: `src/interfaces/mcp/server.py`

MCP tools:
- `run_task`
- `init_rag`
- `rag_query`
- `storage_status`

## 6. Detailed Sequence (Step-by-Step)

### 6.1 Blocking API Request

1. `TaskRequest` validated (Pydantic).
2. `container.resolve_task_params(...)`.
3. `container.run_task(...)`.
4. `ApplicationAgentService.run(...)`.
5. `run_with_safety(...)`.
6. `execution_backend.run(...)` -> `run_agent_task(...)`.
7. Route + RAG prepared.
8. Graph executes and emits final message.
9. Metrics/logging recorded.
10. API responds with `TaskResponse`.

```mermaid
sequenceDiagram
  participant API as interfaces/api/main.py
  participant CTR as AppContainer
  participant SVC as ApplicationAgentService
  participant SAFE as run_with_safety
  participant BACK as ExecutionBackend.run
  participant USE as run_agent_task
  participant GRAPH as create_graph().stream

  API->>CTR: resolve_task_params()
  API->>CTR: run_task(params)
  CTR->>SVC: run()
  SVC->>SAFE: run_with_safety()
  SAFE->>BACK: run(task,...)
  BACK->>USE: run_agent_task()
  USE->>GRAPH: stream(inputs)
  GRAPH-->>USE: events/final message
  USE-->>BACK: AgentRunResult
  BACK-->>SAFE: result
  SAFE-->>SVC: result
  SVC-->>CTR: result
  CTR-->>API: result
```

### 6.2 Streaming API Request

1. Request must set `streaming=true`.
2. Endpoint checks `ENABLE_STREAMING=true`.
3. `container.stream_task(...)` returns async chunk iterator.
4. API wraps each chunk as SSE event.
5. Final `done` or `error` event emitted.

```mermaid
sequenceDiagram
  participant API as /api/v1/tasks/stream
  participant CTR as AppContainer.stream_task
  participant SVC as ApplicationAgentService.astream
  participant AUC as astream_agent_task
  participant LLM as model.astream
  participant SSE as StreamingResponse

  API->>CTR: stream_task(params)
  CTR->>SVC: astream(...)
  SVC->>AUC: astream_agent_task(...)
  AUC-->>SSE: StreamChunk(meta)
  loop each token
    AUC->>LLM: astream() or ainvoke()
    LLM-->>AUC: token/content
    AUC-->>SSE: StreamChunk(token)
  end
  AUC-->>SSE: StreamChunk(done)
  SSE-->>API: event stream
```

### 6.3 UI Request

1. Prompt added to session state + DB.
2. Optional RAG snippet retrieved from vector store.
3. Depending on UI toggle:
   - streaming branch: `app_container.stream_task(...)`
   - graph branch: direct `graph.stream(...)`
4. Response shown and persisted.
5. Token tracker stats rendered.

## 7. Error and Fallback Model

- LLM provider init failure -> fallback to OpenAI in graph wrapper.
- Missing token metadata -> estimated token usage.
- Qdrant unavailable -> Chroma in-memory fallback.
- Web search backend failure -> Tavily direct fallback (when backend is non-direct).
- Streaming provider `astream` failure -> fallback to `ainvoke`.
- Safety timeout/token budget breach -> explicit application exceptions.

## 8. Extension Points (For Future Refactor)

- Replace `BackgroundExecutionBackend` with queue worker.
- Add provider implementations in `ProviderRegistry`.
- Add new web search backend via `SearchBackend` protocol.
- Split UI graph path to fully use app-layer service for single execution model.
- Expand MCP tool registry as plugin package.

### Async Propagation Map

```mermaid
flowchart LR
  REQ[TaskRequest.streaming=true] --> API[FastAPI stream endpoint]
  API --> CON[container.stream_task]
  CON --> SVC[agent_service.astream]
  SVC --> UCASE[astream_agent_task]
  UCASE --> CHUNK[StreamChunk objects]
  CHUNK --> SSE[SSE event_generator]
  SSE --> CLIENT[UI/CLI/API consumer]
```
