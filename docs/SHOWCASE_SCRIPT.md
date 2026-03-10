# Showcase Script (10-15 Minutes)

Use this script to demo the project to interviewers, team members, or learners.

## 1. Opening (1 minute)

Say:
- This is a layered AI coding agent project.
- It supports four runtime modes: UI, API, CLI, MCP.
- Same core orchestration is reused across all interfaces.

Show:
- `README.md` runtime table
- `docs/HLD.md` architecture diagram

## 2. Architecture Walkthrough (3 minutes)

Say:
- Interfaces are thin adapters.
- Application layer owns configuration, safety, and execution strategies.
- Core layer owns graph, routing, tools, and model orchestration.
- Infrastructure layer owns persistence, vectors, sandbox, and observability.

Show:
- `docs/HLD.md` sections 3 to 6
- `docs/LLD.md` sections 2 to 5

## 3. Live CLI Demo (3 minutes)

Run:
```bash
python src/main.py cli run "Explain this repository architecture in 5 bullets" --use-rag
```

Then run streaming:
```bash
python src/main.py cli run "Write a python function for division with error handling" --stream
```

Say:
- First call shows blocking run path.
- Second call shows streaming chunks and token stats.

## 4. Live API Demo (3 minutes)

Run API:
```bash
python src/main.py api
```

Get token:
```bash
curl -X POST http://localhost:8000/api/v1/auth/token -d "username=admin&password=admin"
```

Run task:
```bash
curl -X POST http://localhost:8000/api/v1/tasks \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d "{\"task\":\"Summarize current architecture\",\"user_id\":\"demo\",\"provider\":\"openai\"}"
```

Say:
- API has request logging, validation, auth, and rate limiting.
- `/ready` checks memory/vector/sandbox dependencies.

## 5. RAG and Fallback Demo (2 minutes)

Run:
```bash
python src/main.py cli init-rag --docs-dir data/documents
```

Say:
- Vector backend tries Qdrant first, then Chroma in-memory fallback.
- Memory backend can use PostgreSQL or SQLite fallback based on env.
- This keeps local setup simple while preserving production path.

## 6. MCP Demo (2 minutes)

Run:
```bash
python src/main.py mcp
```

Say:
- Exposes agent operations as MCP tools.
- Can be connected to Claude Desktop.
- Same container and use-cases are reused; no duplicate orchestration.

## 7. Close (1 minute)

Say:
- Current design is learning-friendly but production-oriented.
- Main next step is replacing background stub with real queue workers.
- Architecture is intentionally segregated so future refactors remain low-risk.

## Appendix: Optional Talking Points

- Streaming is backward-compatible: blocking `run` remains unchanged.
- Token tracking supports provider metadata and fallback estimation.
- Web search uses backend abstraction: Tavily direct now, MCP HTTP pluggable.
- Observability includes metrics, structured logs, readiness checks.

