# Production Hardening Plan (Current)

This plan keeps the project learner-friendly while progressively adding production capabilities.

## Current State

Implemented foundations:

- layered architecture (`application/core/infrastructure/interfaces`)
- request validation
- structured request/audit logging
- health + readiness endpoints
- metrics endpoint
- rate limiting (in-memory)
- execution mode abstraction (`sync`, `background_stub`)
- safety envelope (timeout + token budget)
- optional streaming (SSE/CLI/UI)

## Next Hardening Priorities

### 1) Authentication & User Store
- Replace in-memory demo user with persistent user store.
- Add password policy and account lockout rules.
- Keep JWT flows compatible.

### 2) Data & Migrations
- Add migration workflow for memory persistence schema.
- Ensure non-dev profiles use persistent backends.

### 3) Rate Limiting Upgrade
- Keep in-memory limiter for learning.
- Add Redis-backed limiter for production-like profiles.

### 4) Observability Upgrade
- Keep built-in metrics/logs as default.
- Add optional advanced tracing/export stack later.

### 5) Operational Guardrails
- Strengthen prod startup checks:
  - no weak JWT secret
  - no unsafe fallback modes in prod
  - explicit CORS policy

## Profile Policy

- `learning`: maximum simplicity, safe defaults
- `local_prod_like`: stronger settings but still easy local dev
- `prod`: strict checks, persistent dependencies, limited fallbacks

## Guiding Rule

Each change should be:
- opt-in when possible,
- reversible,
- and understandable by a learner without deep ops knowledge.
