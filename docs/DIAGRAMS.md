# Diagrams (Mermaid, Copy-Ready)

Use this file as a single diagram library for slides, docs, and architecture walkthroughs.

## 1. System Context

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

## 2. Layered Architecture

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

## 3. Unified Startup Call Chain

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

## 4. Blocking API Sequence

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

## 5. Streaming (SSE) Sequence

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

## 6. Graph Control Flow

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

## 7. Async Propagation Map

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

## 8. Deployment Views

### 8.1 Local Learning

```mermaid
flowchart LR
  USER[Developer] --> UI[Streamlit UI]
  USER --> CLI[CLI]
  USER --> API[FastAPI]
  UI --> APP[App Process]
  CLI --> APP
  API --> APP
  APP --> SQLITE[(SQLite)]
  APP --> CHROMA[(Chroma in-memory)]
  APP --> LLM[LLM Provider]
```

### 8.2 Production-Like

```mermaid
flowchart LR
  CLIENT[Clients/UI] --> API[FastAPI]
  API --> APP[Application Layer]
  APP --> PG[(PostgreSQL)]
  APP --> QD[(Qdrant)]
  APP --> DOCKER[Docker Sandbox]
  APP --> LLM[LLM Provider]
  APP --> MET[Metrics/Logs]
```

## 9. Editing Notes

- Keep node labels short for slide readability.
- Prefer one diagram per slide.
- If a diagram becomes dense, split by layer or flow.
