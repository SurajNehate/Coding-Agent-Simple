"""Agent task orchestration use-case."""

from dataclasses import dataclass
from datetime import datetime
import os
import asyncio
from typing import Any, AsyncIterator

from langchain_core.messages import HumanMessage, SystemMessage

from src.core.agent.graph import (
    create_graph,
    get_token_tracker,
    reset_token_tracker,
    classify_user_intent,
    get_model,
    CHAT_PROMPT,
    DIRECT_CODE_PROMPT,
    KNOWLEDGE_QA_PROMPT,
)
from src.infrastructure.observability.metrics import metrics_collector


@dataclass
class AgentRunResult:
    response: str
    duration_sec: float
    token_usage: dict[str, Any]
    tool_calls: int
    route: str
    route_reason: str
    rag_status: str
    rag_message: str


@dataclass
class StreamChunk:
    type: str
    content: str
    done: bool = False
    route: str | None = None
    route_reason: str | None = None
    rag_status: str | None = None
    rag_message: str | None = None
    token_usage: dict[str, Any] | None = None


def _iter_text_chunks(text: str, chunk_size: int = 24):
    for i in range(0, len(text), chunk_size):
        yield text[i : i + chunk_size]


def _needs_execution_request(text: str) -> bool:
    if not text:
        return False
    clean = text.strip().lower()
    markers = [
        "run ",
        " run",
        "execute",
        "test",
        "compile",
        "validate",
        "verify",
        "check output",
    ]
    return any(marker in clean for marker in markers)


def _prepare_rag(task: str, use_rag: bool, vector_store):
    rag_context = ""
    rag_status = "disabled"
    rag_message = "RAG is disabled for this request."
    if use_rag:
        rag_stats = vector_store.get_collection_stats()
        if rag_stats.get("status") in {"unavailable", "error"}:
            rag_status = "unavailable"
            rag_message = "RAG backend is unavailable."
        else:
            docs = vector_store.get_context_for_query(task, k=2, max_chars=1200)
            if docs:
                rag_context = f"\n\nRelevant Context:\n{docs}\n"
                rag_status = "hit"
                rag_message = "RAG context attached."
            else:
                rag_status = "miss"
                rag_message = "No relevant RAG context found."
    return rag_context, rag_status, rag_message


def run_agent_task(task: str, provider: str, max_iters: int, use_rag: bool, vector_store) -> AgentRunResult:
    """Run one agent task with optional RAG context."""
    os.environ["DEFAULT_LLM_PROVIDER"] = provider
    reset_token_tracker()

    route, route_reason = classify_user_intent(task)

    rag_context, rag_status, rag_message = _prepare_rag(task, use_rag, vector_store)

    inputs = {
        "messages": [HumanMessage(content=task + rag_context)],
        "iterations": 0,
        "max_iterations": max_iters,
    }

    graph = create_graph()
    final_text = ""
    tool_calls = 0
    tool_failures: dict[str, int] = {}
    start = datetime.now()

    for event in graph.stream(inputs, stream_mode="values"):
        msgs = event.get("messages", [])
        if not msgs:
            continue
        msg = msgs[-1]
        if hasattr(msg, "tool_calls") and msg.tool_calls:
            tool_calls += len(msg.tool_calls)
        if getattr(msg, "type", "") == "tool":
            tool_name = getattr(msg, "name", "unknown")
            tool_output = str(getattr(msg, "content", "")).lower()
            if "error" in tool_output or "failed" in tool_output:
                tool_failures[tool_name] = tool_failures.get(tool_name, 0) + 1
        content = getattr(msg, "content", "")
        if content:
            final_text = str(content)

    elapsed = (datetime.now() - start).total_seconds()
    stats = get_token_tracker().to_dict()
    metrics_collector.record_agent_tokens(
        provider=provider,
        input_tokens=int(stats.get("input_tokens", 0)),
        output_tokens=int(stats.get("output_tokens", 0)),
        total_tokens=int(stats.get("total_tokens", 0)),
    )
    for tool_name, fail_count in tool_failures.items():
        for _ in range(fail_count):
            metrics_collector.record_tool_failure(tool_name)

    return AgentRunResult(
        response=final_text,
        duration_sec=round(elapsed, 2),
        token_usage=stats,
        tool_calls=tool_calls,
        route=route,
        route_reason=route_reason,
        rag_status=rag_status,
        rag_message=rag_message,
    )


async def astream_agent_task(
    task: str,
    provider: str,
    max_iters: int,
    use_rag: bool,
    vector_store,
) -> AsyncIterator[StreamChunk]:
    """
    Streaming variant for token/chunk delivery.
    Keeps sync run path unchanged and falls back safely for tooling-heavy routes.
    """
    os.environ["DEFAULT_LLM_PROVIDER"] = provider
    reset_token_tracker()

    route, route_reason = classify_user_intent(task)
    rag_context, rag_status, rag_message = _prepare_rag(task, use_rag, vector_store)
    base_messages = [HumanMessage(content=task + rag_context)]

    yield StreamChunk(
        type="meta",
        content="stream_started",
        done=False,
        route=route,
        route_reason=route_reason,
        rag_status=rag_status,
        rag_message=rag_message,
    )

    # Tooling/execution path is executed via stable sync flow, then chunked for stream UX.
    if route == "tooling" or _needs_execution_request(task):
        result = await asyncio.to_thread(
            run_agent_task,
            task,
            provider,
            max_iters,
            use_rag,
            vector_store,
        )
        for piece in _iter_text_chunks(result.response or ""):
            yield StreamChunk(type="token", content=piece, done=False)
        yield StreamChunk(
            type="done",
            content="",
            done=True,
            route=result.route,
            route_reason=result.route_reason,
            rag_status=result.rag_status,
            rag_message=result.rag_message,
            token_usage=result.token_usage,
        )
        return

    prompt = CHAT_PROMPT
    if route == "knowledge":
        prompt = KNOWLEDGE_QA_PROMPT
    elif route == "code":
        prompt = DIRECT_CODE_PROMPT

    model = get_model(provider=provider)
    streamed_any = False
    try:
        async for chunk in model.astream([SystemMessage(content=prompt)] + base_messages):
            piece = getattr(chunk, "content", "")
            if isinstance(piece, list):
                piece = "".join(str(x) for x in piece)
            piece = str(piece or "")
            if piece:
                streamed_any = True
                yield StreamChunk(type="token", content=piece, done=False)
    except Exception:
        # Safe fallback to non-stream call if provider astream is unavailable.
        response = await model.ainvoke([SystemMessage(content=prompt)] + base_messages)
        content = str(getattr(response, "content", "") or "")
        for piece in _iter_text_chunks(content):
            yield StreamChunk(type="token", content=piece, done=False)
        streamed_any = True

    if not streamed_any:
        yield StreamChunk(type="token", content="", done=False)

    stats = get_token_tracker().to_dict()
    metrics_collector.record_agent_tokens(
        provider=provider,
        input_tokens=int(stats.get("input_tokens", 0)),
        output_tokens=int(stats.get("output_tokens", 0)),
        total_tokens=int(stats.get("total_tokens", 0)),
    )

    yield StreamChunk(
        type="done",
        content="",
        done=True,
        route=route,
        route_reason=route_reason,
        rag_status=rag_status,
        rag_message=rag_message,
        token_usage=stats,
    )
