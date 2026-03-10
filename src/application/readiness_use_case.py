"""Readiness checks for operational dependencies."""

from typing import Any, Dict


def get_readiness_status(memory_store, vector_store, sandbox) -> Dict[str, Any]:
    """Return readiness details for key runtime dependencies."""
    readiness: Dict[str, Any] = {"ready": True, "dependencies": {}}

    # Memory store readiness (DB session open/close).
    memory_ready = False
    memory_error = None
    try:
        db = memory_store.get_session()
        db.close()
        memory_ready = True
    except Exception as e:
        memory_error = str(e)
    readiness["dependencies"]["memory"] = {
        "ready": memory_ready,
        "error": memory_error,
    }
    readiness["ready"] = readiness["ready"] and memory_ready

    # Vector store readiness.
    vector_ready = False
    vector_error = None
    vector_stats: Dict[str, Any] = {}
    try:
        vector_stats = vector_store.get_collection_stats()
        vector_ready = vector_stats.get("status") == "available"
    except Exception as e:
        vector_error = str(e)
    readiness["dependencies"]["vector"] = {
        "ready": vector_ready,
        "error": vector_error,
        "stats": vector_stats,
    }
    readiness["ready"] = readiness["ready"] and vector_ready

    # Sandbox readiness.
    sandbox_ready = False
    sandbox_error = None
    sandbox_stats: Dict[str, Any] = {}
    try:
        sandbox_ready = bool(sandbox.is_available())
        sandbox_stats = sandbox.get_stats() if sandbox_ready else {"available": False}
        if not sandbox_ready:
            sandbox_error = "Docker sandbox unavailable"
    except Exception as e:
        sandbox_error = str(e)
    readiness["dependencies"]["sandbox"] = {
        "ready": sandbox_ready,
        "error": sandbox_error,
        "stats": sandbox_stats,
    }

    return readiness

