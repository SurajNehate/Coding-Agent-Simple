# Monitoring Guide

This project uses lightweight, built-in observability suitable for learning and local production-like use.

## Endpoints

- Health: `GET /api/v1/health`
- Readiness: `GET /api/v1/ready`
- Metrics: `GET /api/v1/metrics`

## Logs

The API emits structured logs for:

- request started/completed/failed
- auth attempt/success/failure
- task submitted/completed/failed
- task routing decisions (`route`, `route_reason`)

When `LANGGRAPH_DEBUG=true` and profile is `learning` or `local_prod_like`, extra debug logs are emitted around execution:

- `graph_debug_start`
- `graph_debug_end`
- `graph_debug_error`

## Key Metrics

Existing useful metrics include:

- `agent_requests_total`
- `agent_request_duration_seconds`
- `agent_tokens_total{provider,type}`
- `rag_queries_total{status}`
- `rag_context_chars_total`
- `tool_failures_total{tool_name}`
- `agent_timeouts_total`
- `agent_budget_exceeded_total`

## Quick Checks

```bash
curl http://localhost:8000/api/v1/health
curl http://localhost:8000/api/v1/ready
curl http://localhost:8000/api/v1/metrics
```

## Scope Notes

This repo currently does not depend on Jaeger/Prometheus server/Flower as required runtime components.
Those can be added later as optional advanced observability stack.
