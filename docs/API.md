# API Documentation

## Base URL

`http://localhost:8000`

## Authentication

Get token:

```http
POST /api/v1/auth/token
Content-Type: application/x-www-form-urlencoded

username=admin&password=admin
```

Use token header:

```http
Authorization: Bearer <token>
```

## Main Endpoints

### Health

- `GET /api/v1/health`
- `GET /api/v1/ready`

### Run Task (Blocking)

- `POST /api/v1/tasks`
- Returns final response in one call.

Request body:

```json
{
  "task": "Explain this code",
  "user_id": "john",
  "use_rag": true,
  "provider": "openai",
  "max_iterations": 10,
  "streaming": false
}
```

### Submit Task (Fire-and-Poll Stub)

- `POST /api/v1/tasks/submit`
- Controlled by `EXECUTION_MODE`:
  - `sync` -> `not_supported`
  - `background_stub` -> `pending`

### Stream Task (SSE)

- `POST /api/v1/tasks/stream`
- Requires:
  - request body `streaming=true`
  - env `ENABLE_STREAMING=true`
- Response content type: `text/event-stream`

### Task Status

- `GET /api/v1/tasks/{task_id}`
- Returns compatibility status response.

### Sessions

- `GET /api/v1/sessions?user_id=<id>&limit=<n>`

### Metrics

- `GET /api/v1/metrics`
- Prometheus format.

## Task Request Validation

- `task`: 3..5000 chars
- `user_id`: 1..128 chars
- `provider`: `openai|groq|ollama|anthropic`
- `max_iterations`: 1..30

## Notes

- Use `/docs` for interactive Swagger docs.
- Rate limiting is enabled by `RATE_LIMIT_*` env vars.
- Streaming and blocking endpoints are intentionally separate.
