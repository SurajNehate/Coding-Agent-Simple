"""Storage status use-case."""

from typing import Any

from src.application.config import AppConfig


def get_storage_status(config: AppConfig, memory_store, vector_store) -> dict[str, Any]:
    return {
        "database_url": config.database_url,
        "vector": vector_store.get_collection_stats(),
        "memory_backend": "sqlalchemy",
        "memory_manager_available": memory_store is not None,
    }
