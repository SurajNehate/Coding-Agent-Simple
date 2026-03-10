"""Storage diagnostics for conversation DB and vector backend.

Usage:
  python scripts/storage_diagnostics.py
"""

import os
import sqlite3
from typing import List

from dotenv import load_dotenv
from sqlalchemy import create_engine, inspect, text


def print_header(title: str) -> None:
    print(f"\n=== {title} ===")


def db_url_from_env() -> str:
    env_url = os.getenv("DATABASE_URL")
    if env_url:
        return env_url
    os.makedirs("data", exist_ok=True)
    return "sqlite:///data/conversations.db"


def show_conversation_db_status() -> None:
    print_header("Conversation DB")
    db_url = db_url_from_env()
    print(f"DATABASE_URL resolved to: {db_url}")

    try:
        engine = create_engine(db_url)
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        print("Connection: OK")
    except Exception as e:
        print(f"Connection: FAILED ({e})")
        return

    try:
        inspector = inspect(engine)
        tables: List[str] = inspector.get_table_names()
        print(f"Tables: {tables if tables else 'None'}")
    except Exception as e:
        print(f"Table inspection failed: {e}")
        return

    try:
        with engine.connect() as conn:
            if "conversation_sessions" in tables:
                count = conn.execute(text("SELECT COUNT(*) FROM conversation_sessions")).scalar_one()
                print(f"conversation_sessions rows: {count}")
            if "conversation_messages" in tables:
                count = conn.execute(text("SELECT COUNT(*) FROM conversation_messages")).scalar_one()
                print(f"conversation_messages rows: {count}")
    except Exception as e:
        print(f"Row count query failed: {e}")

    if db_url.startswith("sqlite:///"):
        sqlite_path = db_url.replace("sqlite:///", "", 1)
        print(f"SQLite file path: {sqlite_path}")
        print(f"SQLite file exists: {os.path.exists(sqlite_path)}")


def show_sqlite_preview() -> None:
    print_header("SQLite Preview (if sqlite backend)")
    db_url = db_url_from_env()
    if not db_url.startswith("sqlite:///"):
        print("Not using sqlite backend.")
        return

    sqlite_path = db_url.replace("sqlite:///", "", 1)
    if not os.path.exists(sqlite_path):
        print("SQLite file does not exist yet.")
        return

    try:
        conn = sqlite3.connect(sqlite_path)
        cur = conn.cursor()
        cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = [row[0] for row in cur.fetchall()]
        print(f"Tables: {tables}")
        if "conversation_sessions" in tables:
            cur.execute("SELECT id, user_id, created_at FROM conversation_sessions ORDER BY created_at DESC LIMIT 5")
            print("Latest sessions:")
            for row in cur.fetchall():
                print(f"  {row}")
        if "conversation_messages" in tables:
            cur.execute(
                "SELECT session_id, user_id, message_type, created_at, substr(content, 1, 80) "
                "FROM conversation_messages ORDER BY created_at DESC LIMIT 5"
            )
            print("Latest messages:")
            for row in cur.fetchall():
                print(f"  {row}")
        conn.close()
    except Exception as e:
        print(f"SQLite preview failed: {e}")


def show_vector_status() -> None:
    print_header("Vector Backend")
    try:
        from src.infrastructure.rag.vector_store import rag_system
    except Exception as e:
        print(f"Unable to import rag_system: {e}")
        return

    mode = getattr(rag_system, "mode", "unknown")
    print(f"RAG mode: {mode}")

    try:
        stats = rag_system.get_collection_stats()
        print(f"Collection stats: {stats}")
    except Exception as e:
        print(f"Collection stats failed: {e}")

    if mode == "qdrant":
        qdrant_url = os.getenv("QDRANT_URL", "(not set)")
        print(f"QDRANT_URL: {qdrant_url}")
        try:
            if rag_system.client:
                _ = rag_system.client.get_collections()
                print("Qdrant connectivity: OK")
            else:
                print("Qdrant connectivity: FAILED (client missing)")
        except Exception as e:
            print(f"Qdrant connectivity: FAILED ({e})")
    elif mode == "chroma-in-memory":
        print("Using process-local Chroma in-memory fallback.")
        print("Note: Data exists only in current process lifetime.")


def main() -> None:
    load_dotenv()
    show_conversation_db_status()
    show_sqlite_preview()
    show_vector_status()


if __name__ == "__main__":
    main()
