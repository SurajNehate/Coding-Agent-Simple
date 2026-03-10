"""Central provider registry for backend implementations."""

from dataclasses import dataclass

from src.application.config import AppConfig
from src.infrastructure.persistence.postgres import memory_manager
from src.infrastructure.rag.vector_store import rag_system


@dataclass(frozen=True)
class ProviderRegistry:
    """Holds resolved backend providers used by application use-cases."""

    config: AppConfig
    memory: object
    vector: object

    @staticmethod
    def from_config(config: AppConfig) -> "ProviderRegistry":
        # Current approach keeps existing observability/provider behavior.
        # Future: wire alt providers here based on config/profile.
        return ProviderRegistry(
            config=config,
            memory=memory_manager,
            vector=rag_system,
        )

