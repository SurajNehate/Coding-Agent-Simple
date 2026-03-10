# Phase 4 Lite Implementation Checklist

Purpose:
A small, execution-first checklist to implement `docs/PHASE4_PLAN.md` safely without increasing learner complexity.

## Order of Execution

1. 4.1 Execution Mode Abstraction (Lite)
2. 4.2 Safety Envelope (Lite)
3. 4.3 Dev Debug Controls (Lite)
4. 4.4 Deployment Hardening (Lite)

---

## 4.1 Execution Mode Abstraction (Lite)

### Task 1: Add config key
- Add `EXECUTION_MODE` to `AppConfig` with default `sync`.
- Allowed values: `sync`, `background_stub`.

Done when:
- App starts with and without this key.
- Invalid value falls back to `sync` with warning.

### Task 2: Add execution contract
- Create application-level `ExecutionBackend` interface.
- Methods:
  - `run(...) -> AgentRunResult`
  - `submit(...) -> dict` (stub response for fire-and-poll)

Done when:
- Interface can be imported by API/CLI without changing core logic.

### Task 3: Implement `SynchronousExecutionBackend`
- Move existing `run_agent_task(...)` call usage behind backend implementation.

Done when:
- Current API `/api/v1/tasks` behavior is unchanged.

### Task 4: Implement `BackgroundExecutionBackend` stub
- Return synthetic `task_id` and `status=pending`.
- No queue integration yet.

Done when:
- Endpoint returns deterministic stub response in `background_stub` mode.

### Task 5: Wire backend in `AppContainer`
- Resolve backend based on `EXECUTION_MODE`.
- Keep sync as default.

Done when:
- Switching mode requires only env change.

Rollback point:
- Force `EXECUTION_MODE=sync`.

---

## 4.2 Safety Envelope (Lite)

### Task 1: Add config keys
- Add:
  - `AGENT_TIMEOUT_SECONDS` (default: 120)
  - `AGENT_MAX_TOKENS` (default: 12000)

Done when:
- Values load from env and have safe defaults.

### Task 2: Add wrapper function in application layer
- `run_agent_with_safety(...)` wraps backend `run(...)`.
- Enforce global timeout.
- Enforce max token budget from result usage.

Done when:
- Timeout returns explicit failure status/message.
- Budget exceeded returns explicit failure status/message.

### Task 3: Add minimal metrics
- Increment:
  - `agent_timeouts_total`
  - `agent_budget_exceeded_total`

Done when:
- Metrics appear in `/api/v1/metrics` output after triggered events.

Rollback point:
- Bypass wrapper and call backend `run(...)` directly.

---

## 4.3 Dev Debug Controls (Lite)

### Task 1: Add config key
- Add `LANGGRAPH_DEBUG` (default: false).

Done when:
- Key is loaded in config.

### Task 2: Profile gating
- Enable debug mode only when:
  - `APP_PROFILE in {learning, local_prod_like}`
  - and `LANGGRAPH_DEBUG=true`

Done when:
- In `prod`, debug flag has no effect.

### Task 3: Add safe debug logging hook
- Add lightweight trace logs around graph start/end only.
- No behavior changes to core execution.

Done when:
- Debug logs appear only in allowed profiles.

Rollback point:
- Set `LANGGRAPH_DEBUG=false`.

---

## 4.4 Deployment Hardening (Lite)

### Task 1: Update deployment docs
- Add healthcheck/readiness usage examples.
- Add single-node resource recommendations.

Done when:
- Docs include one copy-paste local-prod-like runbook.

### Task 2: Compose notes (no architecture rewrite)
- Add optional `docker-compose.prod.yml` guidance only if simple.
- Keep current compose as primary for learning.

Done when:
- No required new infra for normal developer flow.

Rollback point:
- Continue using existing `docker-compose.yml` only.

---

## Acceptance Gate (Before Phase 5)

- Default developer flow still works with no new required services.
- API sync behavior remains backward compatible.
- New env keys are optional and documented.
- Complexity remains profile-driven and opt-in.

## Suggested Commit Strategy

- Commit 1: 4.1 backend abstraction
- Commit 2: 4.2 safety envelope
- Commit 3: 4.3 debug controls
- Commit 4: 4.4 docs hardening

This keeps each change small and easy to revert.
