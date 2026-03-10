"""Shared task execution DTOs for thin interface adapters."""

from dataclasses import dataclass


@dataclass(frozen=True)
class TaskExecutionParams:
    task: str
    provider: str
    max_iters: int
    use_rag: bool
