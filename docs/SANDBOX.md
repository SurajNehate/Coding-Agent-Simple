# Sandbox Guide

The project executes code in Docker-based sandbox tools (executor path).

## What It Provides

- isolated execution container
- timeout and resource controls
- optional shell/python/js/java execution tools

## Runtime Config

- `SANDBOX_TIMEOUT`
- `SANDBOX_MEMORY_LIMIT`
- `SANDBOX_CPU_LIMIT`

## Check Availability

Use API readiness:

```bash
curl http://localhost:8000/api/v1/ready
```

Look for sandbox readiness details in response.

## Notes

- If Docker is unavailable, sandbox-backed execution features are limited.
- UI/API still run, but execution tools may return availability warnings.
