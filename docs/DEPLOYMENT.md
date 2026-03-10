# Deployment Guide (Phase 4.4 Lite)

This guide is intentionally simple and aligned with the current project stack.
It focuses on single-node, production-like deployment for learning and local ops.

## Current Stack

- API: FastAPI (`python src/main.py api`)
- Memory store: PostgreSQL (or SQLite fallback)
- Vector store: Qdrant (or Chroma in-memory fallback)
- UI: Streamlit (optional local interface)

## 1) Prerequisites

- Docker Desktop / Docker Engine
- Docker Compose v2+
- Python 3.12+ (if running API/UI outside containers)
- `.env` configured from `.env.example`

## 2) Quick Production-Like Start (Single Node)

```bash
docker-compose up -d postgres qdrant
python src/main.py api
```

API base URL: `http://localhost:8000`

## 3) Health and Readiness Checks

Use these endpoints for operational checks:

```bash
curl http://localhost:8000/api/v1/health
curl http://localhost:8000/api/v1/ready
```

Expected intent:
- `/health`: process liveness
- `/ready`: dependency readiness (memory, vector, sandbox, execution backend mode)

## 4) Recommended Resource Guidelines (Single Node)

These are starting points for learning/local-prod-like usage.

| Component | CPU | Memory |
| --- | --- | --- |
| API | 1 vCPU | 1-2 GB |
| PostgreSQL | 1 vCPU | 1 GB |
| Qdrant | 1 vCPU | 1-2 GB |
| Total host recommendation | 2+ vCPU | 4+ GB |

If you enable heavier tool usage, RAG indexing, or concurrent requests, increase memory first.

## 5) Environment Notes

Key runtime controls:

- `APP_PROFILE=learning|local_prod_like|prod`
- `EXECUTION_MODE=sync|background_stub`
- `AGENT_TIMEOUT_SECONDS`
- `AGENT_MAX_TOKENS`
- `RATE_LIMIT_*`
- `ENABLE_STREAMING`

## 6) Optional: Run API in Container

You can run full compose including API:

```bash
docker-compose up -d
```

Then verify:

```bash
curl http://localhost:8000/api/v1/health
curl http://localhost:8000/api/v1/ready
```

## 7) Operational Runbook

Basic commands:

```bash
docker-compose ps
docker-compose logs -f api
docker-compose logs -f postgres
docker-compose logs -f qdrant
```

Restart services:

```bash
docker-compose restart api
docker-compose restart postgres
docker-compose restart qdrant
```

Stop all:

```bash
docker-compose down
```

## 8) Scope Boundaries (Phase 4.4 Lite)

This phase intentionally does not include:

- distributed worker deployment
- horizontal autoscaling
- Redis-first distributed topology
- full OpenTelemetry deployment

Those are deferred to advanced phases to keep developer/learner flow simple.
