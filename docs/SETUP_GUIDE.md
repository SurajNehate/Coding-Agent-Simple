# Setup Guide

## Prerequisites

- Python 3.12+
- Docker Desktop (for sandbox and optional infra containers)
- One LLM provider key (for example `OPENAI_API_KEY`)

## Install

Using `uv`:

```bash
uv sync
```

Using `pip`:

```bash
python -m venv .venv
. .venv/Scripts/activate
pip install -r requirements.txt
```

## Configure Environment

```bash
copy .env.example .env
```

Minimum suggested values:

```env
APP_PROFILE=learning
DEFAULT_LLM_PROVIDER=openai
OPENAI_API_KEY=...
DATABASE_URL=sqlite:///data/conversations.db
QDRANT_URL=
```

## Start Services

### Local quick path (no Docker DB required)

```bash
python src/main.py ui
```

### API with infra containers

```bash
docker-compose up -d postgres qdrant
python src/main.py api
```

### Optional RAG indexing

```bash
python src/main.py cli init-rag --docs-dir data/documents
```

## Verify

```bash
curl http://localhost:8000/api/v1/health
curl http://localhost:8000/api/v1/ready
```

## Notes

- If Qdrant is unavailable, vector backend falls back to Chroma in-memory.
- Memory persistence defaults to SQLite if PostgreSQL is not configured.
