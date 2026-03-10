"""Application-layer safety envelope for agent execution (Phase 4.2 Lite)."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeout

from src.infrastructure.observability.metrics import metrics_collector


def run_with_safety(
    execution_backend,
    *,
    task: str,
    provider: str,
    max_iters: int,
    use_rag: bool,
    timeout_seconds: int,
    max_tokens: int,
    on_success=None,
    on_error=None,
):
    """
    Wrap backend execution with simple safety checks.

    Design intent:
    - keep core graph/tool logic untouched
    - enforce protections at application boundary
    - keep behavior explicit and learner-friendly
    """
    with ThreadPoolExecutor(max_workers=1) as executor:
        future = executor.submit(
            execution_backend.run,
            task,
            provider,
            max_iters,
            use_rag,
        )
        try:
            result = future.result(timeout=max(timeout_seconds, 1))
        except FuturesTimeout as exc:
            metrics_collector.record_agent_timeout()
            if on_error:
                on_error(exc)
            raise TimeoutError(
                f"Agent timeout exceeded ({timeout_seconds}s). "
                "Adjust AGENT_TIMEOUT_SECONDS for longer tasks."
            ) from exc
        except Exception as exc:
            if on_error:
                on_error(exc)
            raise

    total_tokens = int((result.token_usage or {}).get("total_tokens", 0))
    if max_tokens > 0 and total_tokens > max_tokens:
        metrics_collector.record_agent_budget_exceeded()
        budget_error = ValueError(
            f"Agent token budget exceeded: {total_tokens} > {max_tokens}. "
            "Adjust AGENT_MAX_TOKENS or reduce prompt/tool scope."
        )
        if on_error:
            on_error(budget_error)
        raise budget_error
    if on_success:
        on_success(result)

    return result
