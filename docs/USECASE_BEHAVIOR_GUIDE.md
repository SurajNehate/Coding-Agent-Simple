# Use Case Behavior Guide (End-to-End)

This is the complete reference for how the current agent behaves for different input types.
It maps input -> route -> node transitions -> tool usage -> output behavior.

All behavior here is reverse-engineered from:
- `src/core/agent/routing_policy.py`
- `src/core/agent/graph.py`
- `src/application/agent_use_case.py`
- `src/interfaces/api/main.py`

## 1. Quick Routing Rules (Priority Order)

Route classifier priority (top to bottom):
1. `live_web_lookup_markers` -> route `tooling`
2. `conversational_pattern` -> route `chat`
3. `explicit_file_or_project_intent` -> route `tooling`
4. `knowledge_markers` -> route `knowledge`
5. `coding_markers` -> route `code`
6. fallback -> route `chat`

Why this matters:
- The first match wins.
- A prompt that contains "today" will go to `tooling` even if it also looks conversational.

Execution gate (separate from route):
- Executor runs only when execution intent is present (`run/execute/test/compile/validate/verify`).
- `READY_FOR_EXECUTION` alone is not enough unless `execution_requested=true`.

## 2. Route Reason Values

Possible `route_reason` values returned in results:
- `live_web_lookup_markers`
- `conversational_pattern`
- `explicit_file_or_project_intent`
- `knowledge_markers`
- `coding_markers`
- `default_fallback`

## 3. Input -> Route Matrix (Examples)

| Example Input | Expected Route | Reason |
| --- | --- | --- |
| `hi` | `chat` | conversational pattern |
| `what is recursion?` | `chat` (current policy) | conversational pattern |
| `Who is CEO of AgeticCorp?` | `knowledge` | knowledge markers (`ceo`, `company`) |
| `write a program for division in python` | `code` | coding markers |
| `what is today's date?` | `tooling` | live web lookup markers |
| `create file src/utils/math.py` | `tooling` | explicit file/project intent |
| `modify project structure for clean architecture` | `tooling` | explicit file/project intent |
| `write multiplication code and execute it` | `code` + execution gate | execution markers in graph logic |

## 4. Tool Groups by Stage

Generator tools:
- `list_dir`, `read_file`, `write_file`, `run_command`
- `get_project_context`, `search_in_files`, `git_operations`, `find_and_replace`, `web_search`

Executor runtime:
- deterministic executor node (no executor tool-loop node)
- executes code via language-specific runtime tool (python/js/java/shell)
- retries at most 3 times (`execution_attempts`)

## 5. Core Graph Topology

```mermaid
flowchart TD
  START([__start__]) --> GEN[generator]
  GEN -->|tool_calls| GTOOLS[generator_tools]
  GTOOLS --> GEN
  GEN -->|READY_FOR_EXECUTION + execution gate| EXE[executor]
  GEN -->|done/max_iters| END([__end__])
  EXE -->|success| END
  EXE -->|failed + attempts < 3| GEN
  EXE -->|attempts >= 3| END
```

## 6. Case A: Casual Chat (No Tools)

Example input:
- `Hi, how are you?`

Expected behavior:
- Route: `chat`
- Node path: `__start__ -> generator -> __end__`
- Tools: none
- Iterations: generator increments from 0 to 1, then ends

```mermaid
sequenceDiagram
  participant U as User
  participant G as generator_node
  participant M as LLM(CHAT_PROMPT)

  U->>G: casual prompt
  G->>M: invoke chat prompt
  M-->>G: direct response
  G-->>U: final answer
```

## 7. Case B: Knowledge Q&A (Direct, No Tools)

Example input:
- `Who is CEO of AgeticCorp?`

Expected behavior:
- Route: `knowledge`
- Node path: `__start__ -> generator -> __end__`
- Prompt: `KNOWLEDGE_QA_PROMPT`
- Tools: none
- If context missing, model is instructed to say it is not available

```mermaid
sequenceDiagram
  participant U as User
  participant G as generator_node
  participant M as LLM(KNOWLEDGE_QA_PROMPT)

  U->>G: knowledge query
  G->>M: invoke knowledge prompt
  M-->>G: factual answer from available context
  G-->>U: final answer
```

## 8. Case C: Direct Coding Answer (No File Changes)

Example input:
- `Write a Python function for fibonacci`

Expected behavior:
- Route: `code`
- Node path: `__start__ -> generator -> __end__`
- Prompt: `DIRECT_CODE_PROMPT`
- Tools: none
- Returns code directly in chat

Important rule in prompt:
- Do not create/modify files unless explicitly requested.

```mermaid
flowchart LR
  IN[Code request] --> ROUTE[route=code]
  ROUTE --> GEN[generator with DIRECT_CODE_PROMPT]
  GEN --> OUT[Code in response]
```

## 9. Case D: Live Web Lookup (Deterministic Tooling)

Example input:
- `What is today's date?`
- `Latest AI news`

Expected behavior:
- Route: `tooling`
- Reason: `live_web_lookup_markers`
- Deterministic branch in `generator_node`:
  1. call `web_search` directly
  2. if error -> return explicit web-search unavailable message
  3. else summarize search results with factual assistant prompt
- No executor phase for this branch

```mermaid
sequenceDiagram
  participant U as User
  participant G as generator_node
  participant WS as web_search tool
  participant M as LLM(factual summary)

  U->>G: live/fresh question
  G->>WS: web_search(query)
  alt search error
    WS-->>G: Error: ...
    G-->>U: "Web search is currently unavailable..."
  else search success
    WS-->>G: results
    G->>M: summarize with factual instruction
    M-->>G: concise answer
    G-->>U: final answer
  end
```

## 10. Case E: Explicit File/Project Work (Full Tooling Loop)

Example input:
- `Create file src/utils/math.py with add and subtract`
- `Refactor project and update README in repo`

Expected behavior:
- Route: `tooling`
- Reason: `explicit_file_or_project_intent`
- Generator binds tools and may call:
  - read/search/git/project context tools
  - `write_file` / `find_and_replace`
  - shell command tool if needed
- For write/save-only requests, flow ends after generator (no executor).
- For write+execute/test/compile requests, generator may emit `READY_FOR_EXECUTION` and hand off to executor.

```mermaid
flowchart TD
  IN[Explicit file/project request] --> GEN[generator + GENERATOR_TOOLS]
  GEN -->|tool_calls| GTOOLS[generator_tools]
  GTOOLS --> GEN
  GEN -->|READY_FOR_EXECUTION + execution gate| EXE[executor]
  EXE -->|success or stop| END[final response]
```

## 11. Case F: Generator -> Executor Success Path

Example input:
- `Implement function and test it`

Typical iteration timeline:
1. Iteration 0: generator plans/writes code (may call generator tools)
2. generator returns content with `READY_FOR_EXECUTION` (and execution gate is true)
3. executor runs code deterministically (no executor tool loop)
4. if result contains `SUCCESS` (or checkmark), graph ends

```mermaid
sequenceDiagram
  participant G as generator
  participant GT as generator_tools
  participant E as executor
  participant EN as __end__

  G->>GT: optional inspect/write/search tools
  GT-->>G: tool outputs
  G-->>E: READY_FOR_EXECUTION
  E-->>E: execute runtime (python/js/java/shell)
  E-->>E: success=true
  E-->>EN: terminate
```

## 12. Case G: Execution Failure -> Repair Loop

Example input:
- `Write parser and run tests` (with initial bug)

Typical iteration timeline:
1. generator produces code + `READY_FOR_EXECUTION` (execution gate true)
2. executor runs runtime and fails
3. graph routes back to generator with feedback
4. generator fixes code and sends `READY_FOR_EXECUTION` again
5. repeat until success or `execution_attempts` reaches 3

Important:
- `iterations` is incremented in `generator_node`.
- execution retry loop stops when `execution_attempts >= 3`.

```mermaid
flowchart LR
  G1[generator v1] --> E1[executor run]
  E1 -->|failed| G2[generator fix with feedback]
  G2 --> E2[executor run]
  E2 -->|success| END[done]
  E2 -->|failed + max reached| END
```

## 13. Case H: Streaming Non-Tooling Routes

Applies to routes:
- `chat`, `knowledge`, `code`

Behavior in `astream_agent_task`:
1. emit `meta` chunk first (route + rag status)
2. stream tokens from provider `model.astream(...)`
3. fallback to `ainvoke(...)` if astream unsupported/fails
4. emit `done` chunk with token usage

```mermaid
sequenceDiagram
  participant C as Client
  participant S as astream_agent_task
  participant M as model.astream/ainvoke

  S-->>C: meta(route, rag_status)
  loop tokens
    S->>M: astream()
    M-->>S: token piece
    S-->>C: token chunk
  end
  S-->>C: done(token_usage)
```

## 14. Case I: Streaming Tooling Routes

Applies to route:
- `tooling`

Behavior in `astream_agent_task`:
1. emit `meta`
2. run full sync path in thread (`run_agent_task`) for stability
3. chunk final text into fixed-size pieces
4. emit `done`

Note:
- This is pseudo-streaming (chunked final response), not token-by-token model stream.

```mermaid
flowchart LR
  META[emit meta] --> RUN[run_agent_task in thread]
  RUN --> CHUNK[split final text]
  CHUNK --> DONE[emit done with token usage]
```

## 15. RAG Behavior Across Use Cases

RAG prep happens before graph run in application layer.

Statuses:
- `disabled`: `use_rag=false`
- `unavailable`: vector backend down/error
- `miss`: backend ok, no relevant context
- `hit`: context found and appended to user message

```mermaid
flowchart TD
  START[prepare_rag] --> USE{use_rag?}
  USE -->|no| DIS[disabled]
  USE -->|yes| VEC{vector available?}
  VEC -->|no| UNA[unavailable]
  VEC -->|yes| FIND{docs found?}
  FIND -->|no| MISS[miss]
  FIND -->|yes| HIT[hit + append context]
```

## 16. API Endpoint Behavior by Use Case

Blocking endpoint:
- `POST /api/v1/tasks`
- Requires auth
- Rejects `streaming=true`

Streaming endpoint:
- `POST /api/v1/tasks/stream`
- Requires auth
- Requires `streaming=true`
- Requires `ENABLE_STREAMING=true`

Async submit stub endpoint:
- `POST /api/v1/tasks/submit`
- returns `not_supported` in `sync` mode
- returns `pending` in `background_stub` mode

## 17. Full End-to-End Examples

### Example 1: Casual chat
Input:
- `hello`
Expected:
- route `chat`
- no tools
- 1 generator pass -> end

### Example 2: Knowledge question
Input:
- `Who is CEO of AgeticCorp?`
Expected:
- route `knowledge`
- direct answer prompt
- no tools unless prompt changed in future

### Example 3: Direct coding answer
Input:
- `write a python function for division`
Expected:
- route `code`
- code in response body
- no file writes by default

### Example 4: Live web query
Input:
- `what is today's date?`
Expected:
- route `tooling`, reason `live_web_lookup_markers`
- `web_search` deterministic call
- explicit error message if search backend unavailable

### Example 5: Project modification
Input:
- `create file src/utils/math.py with add/subtract and run tests`
Expected:
- route `tooling`, reason `explicit_file_or_project_intent`
- deterministic write+execute branch writes file first for explicit write+execute requests
- executor runs deterministic runtime if `READY_FOR_EXECUTION` is emitted
- possible repair loop on failures

## 18. Studio Debug Checklist per Use Case

For each run in Studio, verify:
1. `route` and `route_reason` match expected case.
2. Node traversal matches expected diagram.
3. Tool calls align with intended route.
4. RAG status (`disabled/hit/miss/unavailable`) is as expected.
5. `max_iterations` termination is respected on failure loops.

---

If behavior differs from this guide, check these files first:
- `src/core/agent/routing_policy.py`
- `src/core/agent/graph.py`
- `src/application/agent_use_case.py`
