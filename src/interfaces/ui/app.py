"""
AI Coding Agent — Streamlit UI
Production-grade interface with:
- Real-time execution flow panel
- Token usage dashboard
- Agent transition visibility
- Tool call + RAG chunk logging
"""

import os
import sys
import time
import uuid
import asyncio
import streamlit as st
from datetime import datetime
from langchain_core.messages import HumanMessage, AIMessage

from dotenv import load_dotenv

# Ensure project root is in python path so imports like 'from src.core...' work
# Current file: src/interfaces/ui/app.py
# Root is ../../../ from here
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../")))

load_dotenv()

from src.core.agent.graph import (
    create_graph,
    get_token_tracker,
    reset_token_tracker,
)
from src.interfaces.common.bootstrap import create_container

try:
    from src.infrastructure.persistence.postgres import memory_manager
except Exception:
    memory_manager = None

MAX_HISTORY_MESSAGES = int(os.getenv("MAX_HISTORY_MESSAGES", "8"))
MAX_MESSAGE_CHARS = int(os.getenv("MAX_MESSAGE_CHARS", "1200"))
RAG_MAX_CHARS = int(os.getenv("RAG_MAX_CHARS", "600"))
ENABLE_STREAMING = os.getenv("ENABLE_STREAMING", "false").lower() == "true"
app_container = create_container()

# ──────────────────────────────────────────────
#  Page Config
# ──────────────────────────────────────────────

st.set_page_config(
    page_title="AI Coding Agent",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded",
)


# ──────────────────────────────────────────────
#  Custom CSS
# ──────────────────────────────────────────────

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700;800&family=JetBrains+Mono:wght@400;500&display=swap');

.stApp {
    font-family: 'Inter', sans-serif;
}

/* Header */
.hero-title {
    text-align: center;
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    font-size: 2.4rem;
    font-weight: 800;
    letter-spacing: -0.02em;
    margin-bottom: 0;
    padding: 0;
}
.hero-sub {
    text-align: center;
    color: #6b7280;
    font-size: 0.95rem;
    margin-top: 0;
}

/* Stat cards */
.stat-row {
    display: flex;
    gap: 12px;
    margin: 12px 0;
}
.stat-card {
    background: linear-gradient(135deg, rgba(102,126,234,0.06) 0%, rgba(118,75,162,0.06) 100%);
    border: 1px solid rgba(102,126,234,0.15);
    border-radius: 10px;
    padding: 10px 16px;
    flex: 1;
    text-align: center;
}
.stat-value {
    font-size: 1.3rem;
    font-weight: 700;
    color: #667eea;
    font-family: 'JetBrains Mono', monospace;
}
.stat-label {
    font-size: 0.7rem;
    color: #6b7280;
    text-transform: uppercase;
    letter-spacing: 0.05em;
}

/* Execution log */
.exec-step {
    border-left: 3px solid #667eea;
    padding: 6px 12px;
    margin: 6px 0;
    background: rgba(102,126,234,0.04);
    border-radius: 0 8px 8px 0;
    font-size: 0.85rem;
}
.exec-step-tool {
    border-left-color: #f59e0b;
    background: rgba(245,158,11,0.04);
}
.exec-step-ok {
    border-left-color: #10b981;
    background: rgba(16,185,129,0.04);
}
.exec-step-err {
    border-left-color: #ef4444;
    background: rgba(239,68,68,0.04);
}
</style>
""", unsafe_allow_html=True)


# ──────────────────────────────────────────────
#  Session State Defaults
# ──────────────────────────────────────────────

if "messages" not in st.session_state:
    st.session_state.messages = []
if "exec_log" not in st.session_state:
    st.session_state.exec_log = []
if "token_stats" not in st.session_state:
    st.session_state.token_stats = {"input": 0, "output": 0, "total": 0, "calls": 0, "model": "—", "duration": 0}
if "running" not in st.session_state:
    st.session_state.running = False
if "user_id" not in st.session_state:
    st.session_state.user_id = os.getenv("STREAMLIT_USER_ID", "streamlit-user")
if "session_id" not in st.session_state:
    st.session_state.session_id = f"ui-{uuid.uuid4()}"
if "db_loaded" not in st.session_state:
    st.session_state.db_loaded = False


def _to_ui_message(msg):
    """Convert LangChain message to Streamlit chat dict."""
    msg_type = getattr(msg, "type", "")
    if msg_type == "human":
        return {"role": "user", "content": msg.content}
    if msg_type == "ai":
        return {"role": "assistant", "content": msg.content}
    return None


def _load_messages_from_db():
    """Load persisted conversation for the current Streamlit session."""
    if not memory_manager:
        return
    if st.session_state.db_loaded:
        return

    try:
        history = memory_manager.get_conversation_history(st.session_state.session_id)
        loaded = []
        for item in history:
            ui_msg = _to_ui_message(item)
            if ui_msg:
                loaded.append(ui_msg)
        if loaded:
            st.session_state.messages = loaded
    except Exception as e:
        st.session_state.exec_log.append({
            "title": "Memory Load Warning",
            "detail": str(e),
            "icon": "⚠️",
            "css": "exec-step-err",
        })
    finally:
        st.session_state.db_loaded = True


def _ensure_db_session():
    """Ensure a DB conversation session exists for this UI session."""
    if not memory_manager:
        return
    try:
        summary = memory_manager.get_session_summary(st.session_state.session_id)
        if not summary:
            memory_manager.create_session(
                session_id=st.session_state.session_id,
                user_id=st.session_state.user_id,
                metadata={"source": "streamlit-ui"},
            )
    except Exception:
        # Non-fatal for UI flow
        return


def _persist_message(message):
    """Persist a single LangChain message in DB."""
    if not memory_manager:
        return
    try:
        _ensure_db_session()
        memory_manager.add_message(
            session_id=st.session_state.session_id,
            user_id=st.session_state.user_id,
            message=message,
        )
    except Exception:
        return


def _trim_text(text: str, max_chars: int = MAX_MESSAGE_CHARS) -> str:
    """Trim long messages before sending to LLM to reduce token usage."""
    if not text:
        return text
    if len(text) <= max_chars:
        return text
    return text[:max_chars] + "\n...[truncated for token control]"


_ensure_db_session()
_load_messages_from_db()


# ──────────────────────────────────────────────
#  Lazy RAG Loader
# ──────────────────────────────────────────────

@st.cache_resource
def load_rag_system():
    """Lazily load RAG to avoid import-time pydantic crash."""
    try:
        from src.infrastructure.rag.vector_store import rag_system
        return rag_system
    except Exception as e:
        st.warning(f"RAG unavailable: {e}")
        return None


def plot_rag_tsne_ui(rag, max_points: int = 500, dimensions: int = 2):
    """Render 2D/3D t-SNE for currently loaded vectors in the active RAG backend."""
    try:
        import numpy as np
        import matplotlib.pyplot as plt
        from sklearn.manifold import TSNE
    except Exception as e:
        st.error(f"t-SNE dependencies missing: {e}")
        st.caption("Install: pip install numpy matplotlib scikit-learn")
        return

    if not rag or not getattr(rag, "vector_store", None):
        st.warning("RAG vector store is unavailable.")
        return

    vectors = []
    try:
        mode = getattr(rag, "mode", "unknown")
        if mode == "qdrant" and getattr(rag, "client", None):
            points, _ = rag.client.scroll(
                collection_name=rag.collection_name,
                with_vectors=True,
                with_payload=True,
                limit=max_points,
            )
            for point in points:
                if point.vector is not None:
                    vectors.append(point.vector)
        elif mode == "chroma-in-memory":
            data = rag.vector_store._collection.get(
                include=["embeddings"],
                limit=max_points,
            )
            embeddings = data.get("embeddings")
            if embeddings is None:
                vectors = []
            else:
                vectors = list(embeddings)
        else:
            st.warning(f"Unsupported RAG mode for t-SNE: {mode}")
            return
    except Exception as e:
        st.error(f"Unable to load vectors for t-SNE: {e}")
        return

    if len(vectors) < 3:
        st.warning("Need at least 3 vectors to render t-SNE.")
        return

    try:
        X = np.array(vectors, dtype=float)
        perplexity = min(30, max(2, len(X) - 1))
        dims = 3 if dimensions == 3 else 2
        Y = TSNE(n_components=dims, perplexity=perplexity, random_state=42).fit_transform(X)
        fig = plt.figure(figsize=(8, 5))
        if dims == 3:
            ax = fig.add_subplot(111, projection="3d")
            ax.scatter(Y[:, 0], Y[:, 1], Y[:, 2], s=12, alpha=0.8)
            ax.set_zlabel("TSNE-3")
            plot_label = "3D"
        else:
            ax = fig.add_subplot(111)
            ax.scatter(Y[:, 0], Y[:, 1], s=12, alpha=0.8)
            plot_label = "2D"
        ax.set_title(f"RAG Vector t-SNE {plot_label} ({len(X)} points)")
        ax.set_xlabel("TSNE-1")
        ax.set_ylabel("TSNE-2")
        st.pyplot(fig)
        st.caption(f"RAG mode: `{mode}`")
    except Exception as e:
        st.error(f"Failed to render t-SNE: {e}")


# ──────────────────────────────────────────────
#  Header
# ──────────────────────────────────────────────

st.markdown('<h1 class="hero-title">🤖 AI Coding Agent</h1>', unsafe_allow_html=True)
st.markdown('<p class="hero-sub">Multi-agent system: Generator → Executor loop with tool orchestration</p>', unsafe_allow_html=True)


# ──────────────────────────────────────────────
#  Sidebar — Configuration
# ──────────────────────────────────────────────

with st.sidebar:
    st.header("⚙️ Configuration")

    provider = st.selectbox(
        "LLM Provider",
        ["openai", "groq", "ollama", "anthropic"],
        index=0,
    )

    max_iters = st.slider("Max Iterations", 1, 20, 10)

    use_rag = st.toggle("📚 RAG Context", value=False)
    streaming_enabled = st.toggle("Token Streaming", value=False, disabled=not ENABLE_STREAMING)
    show_tsne = st.toggle("Show RAG t-SNE", value=False)
    tsne_dims = st.selectbox("t-SNE Dimensions", [2, 3], index=0)
    if streaming_enabled and not ENABLE_STREAMING:
        st.caption("Set ENABLE_STREAMING=true to enable token streaming.")

    st.divider()

    # Token stats
    st.subheader("📊 Token Usage")
    stats = st.session_state.token_stats
    col1, col2 = st.columns(2)
    col1.metric("Input", f"{stats['input']:,}")
    col2.metric("Output", f"{stats['output']:,}")
    col1.metric("Total", f"{stats['total']:,}")
    col2.metric("LLM Calls", stats['calls'])
    st.caption(f"Model: `{stats['model']}`")
    st.caption(f"Duration: `{stats['duration']:.1f}s`")

    # Estimated cost
    cost = (stats['input'] * 0.15 + stats['output'] * 0.60) / 1_000_000
    st.metric("Est. Cost", f"${cost:.4f}")

    st.divider()

    if st.button("🗑️ Clear Conversation", use_container_width=True):
        if memory_manager:
            try:
                memory_manager.delete_session(st.session_state.session_id)
            except Exception:
                pass
        st.session_state.messages = []
        st.session_state.exec_log = []
        st.session_state.token_stats = {"input": 0, "output": 0, "total": 0, "calls": 0, "model": "—", "duration": 0}
        st.session_state.session_id = f"ui-{uuid.uuid4()}"
        st.session_state.db_loaded = False
        _ensure_db_session()
        st.rerun()

    if show_tsne and st.button("Render t-SNE Plot", use_container_width=True):
        rag = load_rag_system()
        plot_rag_tsne_ui(rag, dimensions=tsne_dims)


# ──────────────────────────────────────────────
#  Main Layout: Chat | Execution Log
# ──────────────────────────────────────────────

chat_col, log_col = st.columns([3, 2])

# ── Chat Column ──
with chat_col:
    st.subheader("💬 Chat")

    # Render previous messages
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

# ── Execution Log Column ──
with log_col:
    st.subheader("📋 Execution Flow")

    if not st.session_state.exec_log:
        st.caption("Send a message to see the agent execution flow here.")
    else:
        for entry in st.session_state.exec_log:
            css_class = entry.get("css", "exec-step")
            icon = entry.get("icon", "⚡")
            st.markdown(
                f'<div class="{css_class}"><strong>{icon} {entry["title"]}</strong><br>{entry["detail"]}</div>',
                unsafe_allow_html=True,
            )


# ──────────────────────────────────────────────
#  Chat Input & Agent Execution
# ──────────────────────────────────────────────

if prompt := st.chat_input("Describe a coding task..."):
    # Add user message
    st.session_state.messages.append({"role": "user", "content": prompt})
    _persist_message(HumanMessage(content=prompt))
    with chat_col:
        with st.chat_message("user"):
            st.markdown(prompt)

    # Reset for new run
    reset_token_tracker()
    st.session_state.exec_log = []
    start_time = time.time()

    # Apply provider
    if provider:
        os.environ["DEFAULT_LLM_PROVIDER"] = provider
    task_params = app_container.resolve_task_params(
        task=prompt,
        provider=provider,
        max_iters=max_iters,
        use_rag=use_rag,
    )

    # Convert a windowed history to LangChain messages (token control)
    lc_messages = []
    history_window = st.session_state.messages[-MAX_HISTORY_MESSAGES:]
    for msg in history_window:
        if msg["role"] == "user":
            lc_messages.append(HumanMessage(content=_trim_text(msg["content"])))
        elif msg["role"] == "assistant":
            lc_messages.append(AIMessage(content=_trim_text(msg["content"])))

    # RAG context
    rag_context = ""
    if use_rag:
        rag = load_rag_system()
        if rag:
            try:
                rag_docs = rag.get_context_for_query(prompt, k=2, max_chars=RAG_MAX_CHARS)
                if rag_docs:
                    rag_context = f"\n\nRelevant Context:\n{rag_docs}\n"
                    st.session_state.exec_log.append({
                        "title": "RAG Context Loaded",
                        "detail": f"Retrieved {len(rag_docs)} chars (max {RAG_MAX_CHARS}) from vector store",
                        "icon": "📚",
                        "css": "exec-step",
                    })
                else:
                    st.session_state.exec_log.append({
                        "title": "RAG Context Empty",
                        "detail": "No matching RAG documents found, skipping context injection.",
                        "icon": "ℹ️",
                        "css": "exec-step",
                    })
            except Exception as e:
                st.session_state.exec_log.append({
                    "title": "RAG Error",
                    "detail": str(e),
                    "icon": "⚠️",
                    "css": "exec-step-err",
                })

    # Build final message with RAG
    final_content = prompt + rag_context
    if rag_context:
        lc_messages[-1] = HumanMessage(content=final_content)

    # Inputs
    inputs = {
        "messages": lc_messages,
        "iterations": 0,
    }
    # Handle max_iterations in state if graph supports it or pass in configurable
    # The graph usually takes config via 'configurable' or state. 
    # State has 'max_iterations'.
    inputs["max_iterations"] = task_params.max_iters

    # Log start
    st.session_state.exec_log.append({
        "title": f"Agent Run Started",
        "detail": f"Provider: {provider} | Time: {datetime.now().strftime('%H:%M:%S')}",
        "icon": "🚀",
        "css": "exec-step",
    })

    # ── Stream the graph ──
    graph = create_graph()
    bot_response = ""
    prev_msg_count = len(lc_messages)

    with chat_col:
        with st.chat_message("assistant"):
            response_placeholder = st.empty()
            response_placeholder.markdown("⏳ Thinking...")

    with log_col:
        log_container = st.container()

    if streaming_enabled and ENABLE_STREAMING:
        bot_response = ""
        try:
            async_gen = app_container.stream_task(task_params)
            loop = asyncio.new_event_loop()
            try:
                while True:
                    try:
                        chunk = loop.run_until_complete(async_gen.__anext__())
                    except StopAsyncIteration:
                        break
                    if chunk.type == "token" and chunk.content:
                        bot_response += chunk.content
                        response_placeholder.markdown(bot_response)
                    elif chunk.type == "meta":
                        st.session_state.exec_log.append({
                            "title": "Stream Started",
                            "detail": f"Route: {chunk.route} | RAG: {chunk.rag_status}",
                            "icon": "🌊",
                            "css": "exec-step",
                        })
                    elif chunk.type == "done":
                        st.session_state.exec_log.append({
                            "title": "Stream Completed",
                            "detail": f"RAG: {chunk.rag_status}",
                            "icon": "✅",
                            "css": "exec-step-ok",
                        })
                with log_container:
                    for entry in st.session_state.exec_log[-5:]:
                        css_class = entry.get("css", "exec-step")
                        icon = entry.get("icon", "⚡")
                        st.markdown(
                            f'<div class="{css_class}"><strong>{icon} {entry["title"]}</strong><br>{entry["detail"]}</div>',
                            unsafe_allow_html=True,
                        )
            finally:
                loop.close()
        except Exception as e:
            bot_response = f"❌ Error: {str(e)}"
            response_placeholder.markdown(bot_response)
            st.session_state.exec_log.append({
                "title": "Streaming Error",
                "detail": str(e),
                "icon": "❌",
                "css": "exec-step-err",
            })

        elapsed = time.time() - start_time
        tracker = get_token_tracker()
        data = tracker.to_dict()
        st.session_state.token_stats = {
            "input": data["input_tokens"],
            "output": data["output_tokens"],
            "total": data["total_tokens"],
            "calls": data["llm_calls"],
            "model": data["model"] or provider,
            "duration": elapsed,
        }
        st.session_state.exec_log.append({
            "title": f"Run Completed in {elapsed:.1f}s",
            "detail": f"Tokens: {data['total_tokens']:,} | LLM calls: {data['llm_calls']}",
            "icon": "⏱️",
            "css": "exec-step-ok",
        })
        if bot_response:
            st.session_state.messages.append({"role": "assistant", "content": bot_response})
            _persist_message(AIMessage(content=bot_response))
        else:
            st.session_state.messages.append({"role": "assistant", "content": "(No response generated)"})
            _persist_message(AIMessage(content="(No response generated)"))
        st.rerun()

    try:
        for event in graph.stream(inputs, stream_mode="values"):
            if "messages" not in event or not event["messages"]:
                continue

            all_msgs = event["messages"]
            if len(all_msgs) <= prev_msg_count:
                continue

            # Process new messages
            for msg in all_msgs[prev_msg_count:]:
                content = msg.content if hasattr(msg, "content") else str(msg)
                is_tool_call = hasattr(msg, "tool_calls") and msg.tool_calls
                is_tool_result = hasattr(msg, "type") and msg.type == "tool"
                is_ai = hasattr(msg, "type") and msg.type == "ai"

                if is_tool_call:
                    for tc in msg.tool_calls:
                        name = tc.get("name", "unknown")
                        args = str(tc.get("args", {}))
                        if len(args) > 200:
                            args = args[:200] + "..."
                        st.session_state.exec_log.append({
                            "title": f"Tool Call: {name}",
                            "detail": f"<code>{args}</code>",
                            "icon": "🔧",
                            "css": "exec-step-tool",
                        })

                elif is_tool_result:
                    tool_name = getattr(msg, "name", "unknown")
                    result_text = str(content)[:300]
                    if len(str(content)) > 300:
                        result_text += "..."
                    status = "✅" if "error" not in result_text.lower() else "⚠️"
                    st.session_state.exec_log.append({
                        "title": f"Tool Result: {tool_name}",
                        "detail": f"<code>{result_text}</code>",
                        "icon": status,
                        "css": "exec-step-ok" if status == "✅" else "exec-step-err",
                    })

                elif is_ai and content:
                    if "READY_FOR_EXECUTION" in content:
                        st.session_state.exec_log.append({
                            "title": "Generator → Executor",
                            "detail": "Code is ready. Handing off to Executor Agent.",
                            "icon": "⚡",
                            "css": "exec-step",
                        })
                    elif "SUCCESS" in content or "✅" in content:
                        st.session_state.exec_log.append({
                            "title": "Execution Successful",
                            "detail": content[:200],
                            "icon": "✅",
                            "css": "exec-step-ok",
                        })
                        bot_response = content
                    elif "Execution failed" in content or "❌" in content:
                        st.session_state.exec_log.append({
                            "title": "Execution Failed",
                            "detail": content[:200],
                            "icon": "❌",
                            "css": "exec-step-err",
                        })
                    else:
                        bot_response = content
                        st.session_state.exec_log.append({
                            "title": "Agent Response",
                            "detail": content[:150] + ("..." if len(content) > 150 else ""),
                            "icon": "💬",
                            "css": "exec-step",
                        })

            prev_msg_count = len(all_msgs)

            # Live update the response
            if bot_response:
                response_placeholder.markdown(bot_response)

            # Redraw log
            with log_container:
                for entry in st.session_state.exec_log[-5:]:
                    css_class = entry.get("css", "exec-step")
                    icon = entry.get("icon", "⚡")
                    st.markdown(
                        f'<div class="{css_class}"><strong>{icon} {entry["title"]}</strong><br>{entry["detail"]}</div>',
                        unsafe_allow_html=True,
                    )

    except Exception as e:
        bot_response = f"❌ Error: {str(e)}"
        response_placeholder.markdown(bot_response)
        st.session_state.exec_log.append({
            "title": "Error",
            "detail": str(e),
            "icon": "❌",
            "css": "exec-step-err",
        })

    # Final stats
    elapsed = time.time() - start_time
    tracker = get_token_tracker()
    data = tracker.to_dict()
    st.session_state.token_stats = {
        "input": data["input_tokens"],
        "output": data["output_tokens"],
        "total": data["total_tokens"],
        "calls": data["llm_calls"],
        "model": data["model"] or provider,
        "duration": elapsed,
    }

    st.session_state.exec_log.append({
        "title": f"Run Completed in {elapsed:.1f}s",
        "detail": f"Tokens: {data['total_tokens']:,} | LLM calls: {data['llm_calls']}",
        "icon": "⏱️",
        "css": "exec-step-ok",
    })

    # Save assistant message
    if bot_response:
        st.session_state.messages.append({"role": "assistant", "content": bot_response})
        _persist_message(AIMessage(content=bot_response))
    else:
        st.session_state.messages.append({"role": "assistant", "content": "(No response generated)"})
        _persist_message(AIMessage(content="(No response generated)"))

    # Rerun to redraw with final state
    st.rerun()
