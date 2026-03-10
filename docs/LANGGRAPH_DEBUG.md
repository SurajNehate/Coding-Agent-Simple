# LangGraph Debugging (Studio + Tracing)

This guide shows how to trace and debug the project graph with LangSmith and LangGraph Studio.

## 1. Environment Setup

In `.env`, set:

```env
LANGGRAPH_DEBUG=true
APP_PROFILE=learning

LANGSMITH_TRACING=true
LANGSMITH_ENDPOINT=https://api.smith.langchain.com
LANGSMITH_API_KEY=lsv2_...
LANGSMITH_PROJECT=Coding-Agent
LANGCHAIN_TRACING_V2=true
```

Notes:
- `LANGGRAPH_DEBUG=true` enables local graph debug logs in this project.
- LangSmith variables enable remote trace visibility.

## 2. Generate Traces (Normal Run)

Run any mode and execute a task:

```bash
python src/main.py cli run "Explain project architecture in 5 bullets" --use-rag
```

Then open your LangSmith project dashboard and inspect runs/spans.

## 3. Run LangGraph Studio Locally

Project config file already added:
- `langgraph.json`

Install CLI (if missing):

```bash
pip install -U "langgraph-cli[inmem]"
```

Start Studio/dev server from project root:

```bash
langgraph dev --config langgraph.json
```

Open the local URL shown in terminal (typically `http://127.0.0.1:2024`).

## 4. Sample Input State for Studio

Use this state:

```json
{
  "messages": [
    {
      "type": "human",
      "content": "Write a python function for division with zero check"
    }
  ],
  "iterations": 0,
  "max_iterations": 6
}
```

Good first prompts for debugging:
- simple chat prompt (tests chat route)
- factual prompt (tests knowledge route)
- coding prompt (tests code route)
- date/news prompt (tests tooling/web-search route)

## 5. What to Inspect During Debug

1. Route decision from `classify_user_intent`.
2. Node transitions (`generator -> generator_tools -> generator -> executor -> end`, when execution is requested).
3. Tool call payloads and tool results.
4. Final token usage and fallback source (`provider` vs `estimated`).
5. RAG status (`hit`, `miss`, `unavailable`, `disabled`).

## 6. Common Issues

1. No traces in LangSmith:
- verify `LANGSMITH_API_KEY` and `LANGSMITH_TRACING=true`
- verify task actually triggered an LLM call

2. Studio fails to start:
- verify `langgraph-cli[inmem]` installed
- run from repository root where `langgraph.json` exists

3. Tooling route errors:
- check sandbox/web search dependencies and env keys

## 7. Current Project Behavior Clarification

- This codebase has explicit callback wiring for Langfuse in `src/core/agent/graph.py`.
- LangSmith tracing is currently environment-driven.
- You can use either or both, but for simplicity keep one tracing backend active during debugging.
