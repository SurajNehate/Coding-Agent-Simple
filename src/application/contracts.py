"""Thin contracts to keep interfaces decoupled from infrastructure implementations."""

from typing import Protocol, Optional, Any


class MemoryStore(Protocol):
    def get_user_sessions(self, user_id: str, limit: int = 10) -> list[Any]:
        ...

    def create_session(self, session_id: str, user_id: str, metadata: Optional[dict] = None) -> Any:
        ...

    def get_conversation_history(self, session_id: str, limit: Optional[int] = None) -> list[Any]:
        ...


class VectorStore(Protocol):
    def load_documents_from_directory(self, directory: str, file_types: list[str] = [".txt", ".pdf", ".md"]) -> list[Any]:
        ...

    def add_documents(self, documents: list[Any]) -> list[str]:
        ...

    def get_context_for_query(self, query: str, k: int = 3, max_chars: int = 2000) -> str:
        ...

    def get_collection_stats(self) -> dict:
        ...


class ExecutionBackend(Protocol):
    """
    Phase 4.1 execution backend contract.

    Why this exists:
    - keeps API/CLI/UI independent from execution strategy
    - allows switching sync/background mode via config
    - preserves SOLID by depending on abstraction, not concrete flow
    """

    def run(self, task: str, provider: str, max_iters: int, use_rag: bool) -> Any:
        """Blocking execution path (current default behavior)."""
        ...

    def submit(self, task: str, provider: str, max_iters: int, use_rag: bool) -> dict:
        """
        Non-blocking submission path.
        In Phase 4.1 this can be a stub response for background execution mode.
        """
        ...
