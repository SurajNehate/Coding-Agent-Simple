# PHASE 4 (Lite) - Learner-Friendly Production Foundations

Goal:
Add high-value production concepts without overloading architecture complexity.

Principles:
- Keep core agent logic unchanged.
- Add wrappers in `application` layer.
- Keep defaults simple for `learning` profile.
- Make advanced behavior optional and profile-driven.

---

## 4.1 Execution Mode Abstraction (Lite)

Scope (Now):
- Define `ExecutionBackend` contract in application layer.
- Implement:
  - `SynchronousExecutionBackend` (default, current behavior)
  - `BackgroundExecutionBackend` (stub only, no Redis/Celery integration yet)
- Add config switch in `AppConfig`:
  - `EXECUTION_MODE=sync|background_stub`
- API behavior:
  - Keep current blocking endpoint unchanged.
  - Add optional fire-and-poll contract only as stub response.

Out of Scope (Later):
- Real queue worker (Celery/RQ/Redis).
- Persistent distributed task state.

Complexity:
- Low to Medium.

---

## 4.2 Safety Envelope (Lite)

Scope (Now):
- Add external wrapper around agent invocation with:
  - global task timeout
  - max token budget check
- Config keys:
  - `AGENT_TIMEOUT_SECONDS`
  - `AGENT_MAX_TOKENS`
- Add minimal metrics:
  - `agent_timeouts_total`
  - `agent_budget_exceeded_total`

Out of Scope (Later):
- Per-iteration timeout.
- Circuit breaker.
- Retry classification engine.

Complexity:
- Medium.

---

## 4.3 Dev Debug Controls (Lite)

Scope (Now):
- Add profile-gated debug toggle:
  - `LANGGRAPH_DEBUG=true|false`
- Enable only for:
  - `learning`
  - `local_prod_like`
- No behavior change in `prod`.

Out of Scope (Later):
- Full evaluation framework and datasets.
- Advanced benchmark runners.

Complexity:
- Low.

---

## 4.4 Deployment Hardening (Lite)

Scope (Now):
- Keep current Docker setup.
- Add documentation updates only:
  - recommended healthcheck endpoints (`/health`, `/ready`)
  - basic CPU/memory guideline table
  - single-node production-like compose example (no scaling claims)

Out of Scope (Later):
- Multi-stage image optimization pass.
- Horizontal scaling architecture.
- Redis-first distributed topology.

Complexity:
- Low.

---

## Deferred to Phase 5 (Advanced)

- Distributed rate limiter with Redis.
- Full OpenTelemetry stack (Jaeger/Tempo/OTLP).
- Real background execution pipeline.
- Full evaluation harness + scoring dashboard.

Reason:
- Valuable features, but they add substantial ops and cognitive overhead for learners.

---

## Deliverables Format (for each 4.x step)

- Short architecture note (max 1 page)
- File change list
- Risk note (top 3 risks + mitigations)
- Backward compatibility check

Wait for approval before implementation of each step.
