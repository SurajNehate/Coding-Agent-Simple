# High Level Design (HLD)

This document explains the system at architecture level for learning and showcasing.
It is reverse-engineered from the current codebase.

## 1. Purpose

Build a developer-friendly AI coding agent platform that supports:
- Interactive UI use
- API integration
- CLI automation
- MCP tool exposure for desktop assistants

## 2. System Context

External systems:
- LLM providers: OpenAI, Groq, Anthropic, Ollama
- Vector DB: Qdrant (primary), Chroma in-memory (fallback)
- Memory DB: PostgreSQL (primary), SQLite file (fallback)
- Optional web search: Tavily direct or MCP-over-HTTP backend
- Optional tracing: Langfuse
- Optional execution sandbox: Docker

Users and clients:
- Local developer using Streamlit UI
- Backend client using FastAPI
- Terminal user using CLI
- MCP client (Claude Desktop, etc.)

### Context Diagram

```mermaid
flowchart LR
  U1[Developer - UI] --> UI[Streamlit UI]
  U2[Client App] --> API[FastAPI]
  U3[Terminal User] --> CLI[Typer CLI]
  U4[MCP Client] --> MCP[MCP Server]

  UI --> APP[Application Container]
  API --> APP
  CLI --> APP
  MCP --> APP

  APP --> CORE[Agent Core - LangGraph]
  CORE --> LLM[LLM Providers]
  CORE --> TOOLS[Tool Layer]
  APP --> MEM[Memory Store]
  APP --> VEC[Vector Store]
  TOOLS --> SBX[Docker Sandbox]
  TOOLS --> WEB[Web Search Backend]
```

## 3. Architecture Style

Layered architecture with thin adapters and centralized container wiring:

```text
Interfaces (UI/API/CLI/MCP)
        |
Application (container, config, use-cases, safety envelope)
        |
Core (agent graph, routing policy, prompts, tools, llm adapter)
        |
Infrastructure (db, vector, sandbox, metrics, tracing, security)
```

Design goals:
- Keep runtime modes consistent through one `AppContainer`
- Keep orchestration in application/core, not in interfaces
- Keep infrastructure replaceable with fallback providers

### Container Diagram

```mermaid
flowchart TB
  subgraph Interfaces
    API_I[API]
    CLI_I[CLI]
    UI_I[UI]
    MCP_I[MCP]
  end

  subgraph Application
    CFG[AppConfig]
    CTR[AppContainer]
    SVC[ApplicationAgentService]
    SAFE[Safety Envelope]
    EXE[ExecutionBackend]
  end

  subgraph Core
    G[LangGraph]
    RP[Routing Policy]
    PR[Prompts]
    TL[Tools]
  end

  subgraph Infrastructure
    DB[Memory Manager]
    VS[RAG System]
    MET[Metrics/Logs]
    SB[Sandbox]
  end

  API_I --> CTR
  CLI_I --> CTR
  UI_I --> CTR
  MCP_I --> CTR
  CTR --> CFG
  CTR --> SVC
  SVC --> SAFE
  SAFE --> EXE
  EXE --> G
  G --> RP
  G --> PR
  G --> TL
  CTR --> DB
  CTR --> VS
  TL --> SB
  SAFE --> MET
  CTR --> MET
```

## 4. Runtime Modes

- `python src/main.py ui`: Streamlit UI
- `python src/main.py api`: FastAPI server
- `python src/main.py cli`: Typer CLI
- `python src/main.py mcp`: MCP stdio server

All modes route through `src/interfaces/common/bootstrap.py` to build `AppContainer`.

## 5. Major Components

1. Interface Adapters
- API endpoint contracts, auth, SSE streaming
- CLI command parsing and stdout flow
- UI chat + execution panel + t-SNE rendering
- MCP tool registration (`run_task`, `init_rag`, `rag_query`, `storage_status`)

2. Application Layer
- `AppConfig`: env-driven behavior
- `ProviderRegistry`: memory/vector provider binding
- `ApplicationAgentService`: unified `run`, `submit`, `astream`
- `ExecutionBackend`: strategy (`sync` or `background_stub`)
- `run_with_safety`: timeout + token budget envelope
- Task DTO normalization for all interfaces

3. Core Layer
- LangGraph generator/executor workflow
- Deterministic routing policy (`chat`, `knowledge`, `code`, `tooling`)
- Prompt modules and token usage resolver
- Tool set: filesystem, terminal, search, web search, sandbox execution

4. Infrastructure Layer
- SQLAlchemy memory persistence
- Vector indexing/retrieval via Qdrant/Chroma
- Prometheus metrics + structured logs
- Docker sandbox manager

## 6. Primary End-to-End Flows

### 6.1 API Blocking Flow

1. Client calls `POST /api/v1/tasks`
2. API validates request/auth + applies rate limit
3. API resolves task params via container
4. Application safety envelope executes backend run
5. Core graph runs routing/tooling/LLM loop
6. Result returned with route + RAG status
7. Metrics and structured logs emitted

```mermaid
sequenceDiagram
  participant C as API Client
  participant A as FastAPI
  participant CT as AppContainer
  participant AS as AgentService
  participant SE as SafetyEnvelope
  participant EB as ExecutionBackend
  participant AG as Agent Graph

  C->>A: POST /api/v1/tasks
  A->>CT: resolve_task_params()
  A->>CT: run_task(params)
  CT->>AS: run()
  AS->>SE: run_with_safety()
  SE->>EB: run()
  EB->>AG: run_agent_task()
  AG-->>EB: AgentRunResult
  EB-->>SE: result
  SE-->>AS: result
  AS-->>CT: result
  CT-->>A: result
  A-->>C: TaskResponse
```

### 6.2 API Streaming Flow (SSE)

1. Client calls `POST /api/v1/tasks/stream` with `streaming=true`
2. API checks `ENABLE_STREAMING=true`
3. Application returns async chunk stream
4. API emits SSE events (`chunk`, `done`, `error`)
5. Client renders progressively

```mermaid
sequenceDiagram
  participant C as API Client
  participant A as FastAPI SSE
  participant CT as AppContainer
  participant AS as AgentService
  participant AU as astream_agent_task
  participant M as LLM/Graph

  C->>A: POST /api/v1/tasks/stream (streaming=true)
  A->>CT: stream_task(params)
  CT->>AS: astream()
  AS->>AU: astream_agent_task()
  AU->>A: meta chunk
  loop token stream
    AU->>M: astream/ainvoke
    M-->>AU: token chunk
    AU-->>A: StreamChunk(token)
    A-->>C: SSE event: chunk
  end
  AU-->>A: StreamChunk(done)
  A-->>C: SSE event: done
```

### 6.3 UI Flow

1. User sends prompt in Streamlit chat
2. UI loads/reuses persisted conversation session
3. Optional RAG context appended to latest user message
4. Uses direct graph stream or app streaming path (toggle-based)
5. UI updates response/token stats/execution log in real time
6. Messages persisted into DB memory manager

### 6.4 CLI Flow

1. User runs `cli run` or `cli init-rag`
2. CLI resolves params through container
3. Executes blocking or streaming path
4. Prints response and token stats to stdout

### 6.5 MCP Flow

1. MCP client connects over stdio
2. Calls tool (`run_task`, etc.)
3. Tool delegates to container use-cases
4. Returns structured result to MCP client

## 7. Data Design (High Level)

Memory store tables:
- `conversation_sessions`
- `conversation_messages`

Vector store collection:
- `coding_agent_docs` (Qdrant or Chroma equivalent)

Storage fallback behavior:
- Memory: PostgreSQL URL expected; if default postgres not explicitly configured, fallback to SQLite file.
- Vector: Qdrant if URL available; otherwise Chroma in-memory and optional auto-seed from `data/documents`.

## 8. Cross-Cutting Concerns

Security:
- JWT token auth for API task endpoints
- Basic request constraints via Pydantic
- Rate limiting (in-memory, per path/IP)

Observability:
- Structured logs (request/task/audit)
- Prometheus metrics (`/api/v1/metrics`)
- Readiness checks (`/api/v1/ready`)
- Optional Langfuse callback

Operational controls:
- Profile-based config (`learning`, `local_prod_like`, `prod`)
- Safety envelope (`AGENT_TIMEOUT_SECONDS`, `AGENT_MAX_TOKENS`)
- Execution mode flag (`EXECUTION_MODE`)

## 9. Deployment View

Minimum local:
- Python process only (UI/CLI/API)
- SQLite + Chroma in-memory fallback

Production-like:
- API process + DB + vector DB + Docker sandbox
- Optional reverse proxy and monitoring stack

## 10. Known Constraints

- Background execution is a stub in current phase.
- API rate limiting is process-local (not distributed).
- Some provider token usage is estimated when metadata is missing.
- UI and API can differ in session semantics based on launch mode/process lifetime.

## 11. Evolution Path

Near-term productionization path:
1. Replace background stub with queue worker
2. Distributed rate limiting (Redis)
3. Harden auth/user model and audit trail
4. Separate MCP tool plugin registry for multi-tool expansion
5. Add deployment manifests and SLO-based alerting
