"""RAG-related use-cases."""

from typing import Any
from src.infrastructure.observability.metrics import metrics_collector

def init_rag_documents(docs_dir: str, vector_store) -> dict[str, Any]:
    """Load and index documents into active vector backend."""
    documents = vector_store.load_documents_from_directory(docs_dir)
    ids = vector_store.add_documents(documents)
    stats = vector_store.get_collection_stats()
    return {
        "docs_loaded": len(documents),
        "chunks_added": len(ids),
        "stats": stats,
    }


def query_rag_context(query: str, vector_store, k: int = 3, max_chars: int = 1200) -> dict[str, Any]:
    stats = vector_store.get_collection_stats()
    if stats.get("status") in {"unavailable", "error"}:
        metrics_collector.record_rag_query(status="unavailable", context_chars=0)
        return {
            "query": query,
            "k": k,
            "max_chars": max_chars,
            "has_context": False,
            "context": "",
            "status": "unavailable",
            "message": "RAG backend is unavailable.",
            "rag_stats": stats,
        }

    context = vector_store.get_context_for_query(query, k=k, max_chars=max_chars)
    context_chars = len(context or "")
    if context_chars > 0:
        metrics_collector.record_rag_query(status="hit", context_chars=context_chars)
        status = "hit"
        message = "RAG context retrieved successfully."
    else:
        metrics_collector.record_rag_query(status="miss", context_chars=0)
        status = "miss"
        message = "No relevant RAG context found for this query."

    return {
        "query": query,
        "k": k,
        "max_chars": max_chars,
        "has_context": bool(context),
        "context": context,
        "status": status,
        "message": message,
        "rag_stats": stats,
    }
