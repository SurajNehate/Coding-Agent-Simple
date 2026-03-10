"""Unified application service facade for agent execution paths."""

from dataclasses import dataclass
from typing import Any

from src.application.agent_use_case import astream_agent_task
from src.application.safety_envelope import run_with_safety
from src.application.contracts import ExecutionBackend


@dataclass(frozen=True)
class ApplicationAgentService:
    """
    Single facade used by interfaces to access agent functionality.

    Keeps interface adapters thin and prevents duplicate orchestration logic.
    """

    execution_backend: ExecutionBackend
    vector_store: Any
    timeout_seconds: int
    max_tokens: int

    def run(self, task: str, provider: str, max_iters: int, use_rag: bool, on_success=None, on_error=None):
        return run_with_safety(
            self.execution_backend,
            task=task,
            provider=provider,
            max_iters=max_iters,
            use_rag=use_rag,
            timeout_seconds=self.timeout_seconds,
            max_tokens=self.max_tokens,
            on_success=on_success,
            on_error=on_error,
        )

    def submit(self, task: str, provider: str, max_iters: int, use_rag: bool) -> dict:
        return self.execution_backend.submit(
            task=task,
            provider=provider,
            max_iters=max_iters,
            use_rag=use_rag,
        )

    def astream(self, task: str, provider: str, max_iters: int, use_rag: bool):
        return astream_agent_task(
            task=task,
            provider=provider,
            max_iters=max_iters,
            use_rag=use_rag,
            vector_store=self.vector_store,
        )
