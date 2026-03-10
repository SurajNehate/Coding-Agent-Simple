"""Execution backend implementations for Phase 4.1."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import uuid
from typing import Any

from src.application.agent_use_case import AgentRunResult, run_agent_task


@dataclass
class SynchronousExecutionBackend:
    """
    Default backend that preserves current blocking behavior.

    This class intentionally delegates to the existing agent use-case so core
    orchestration stays unchanged.
    """

    vector_store: Any

    def run(self, task: str, provider: str, max_iters: int, use_rag: bool) -> AgentRunResult:
        return run_agent_task(
            task=task,
            provider=provider,
            max_iters=max_iters,
            use_rag=use_rag,
            vector_store=self.vector_store,
        )

    def submit(self, task: str, provider: str, max_iters: int, use_rag: bool) -> dict:
        # In sync mode, fire-and-poll is intentionally not queued.
        return {
            "task_id": str(uuid.uuid4()),
            "status": "not_supported",
            "mode": "sync",
            "message": "Fire-and-poll is not available in sync mode.",
            "created_at": datetime.utcnow().isoformat(),
        }


@dataclass
class BackgroundExecutionBackend:
    """
    Stub backend for future background queue integration.

    Learning-safe behavior:
    - run() intentionally falls back to sync use-case
    - submit() returns a deterministic pending response
    """

    vector_store: Any

    def run(self, task: str, provider: str, max_iters: int, use_rag: bool) -> AgentRunResult:
        # Stub mode still supports blocking endpoint by delegating to sync flow.
        return run_agent_task(
            task=task,
            provider=provider,
            max_iters=max_iters,
            use_rag=use_rag,
            vector_store=self.vector_store,
        )

    def submit(self, task: str, provider: str, max_iters: int, use_rag: bool) -> dict:
        return {
            "task_id": str(uuid.uuid4()),
            "status": "pending",
            "mode": "background_stub",
            "message": "Task accepted by background stub backend (no worker configured yet).",
            "created_at": datetime.utcnow().isoformat(),
        }


def create_execution_backend(mode: str, vector_store: Any):
    """Factory to keep backend selection in one place."""
    if mode == "background_stub":
        return BackgroundExecutionBackend(vector_store=vector_store)
    return SynchronousExecutionBackend(vector_store=vector_store)
