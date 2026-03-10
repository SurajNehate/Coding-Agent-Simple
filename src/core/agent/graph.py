"""
AI Coding Agent - LangGraph orchestration.
Simplified execution flow:
- Write/create requests use generator tools.
- Execution happens only when the user explicitly requests it.
- Executor is deterministic (no extra LLM/tool loop), with max 3 retries.
"""

import os
import re
from typing import Dict, Any, Optional

import structlog
from dotenv import load_dotenv
from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage
from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolNode

from src.core.agent.state import AgentState
from src.core.agent.prompts import (
    GENERATOR_PROMPT,
    CHAT_PROMPT,
    DIRECT_CODE_PROMPT,
    KNOWLEDGE_QA_PROMPT,
)
from src.core.agent.routing_policy import classify_user_intent
from src.core.agent.token_usage_resolver import (
    extract_usage_tokens,
    extract_from_generation,
    estimate_tokens_from_chars,
)
from src.core.logic.llm import get_llm
from src.core.tools.filesystem import (
    list_dir,
    read_file,
    write_file,
    get_project_context,
)
from src.core.tools.search import search_in_files, git_operations, find_and_replace
from src.core.tools.terminal import run_command
from src.core.tools.web_search import web_search
from src.core.tools.sandbox import (
    execute_python_code,
    execute_shell_command,
    execute_javascript_code,
    execute_java_code,
)
from src.infrastructure.sandbox.docker_manager import sandbox

load_dotenv()
logger = structlog.get_logger()


class TokenUsageHandler(BaseCallbackHandler):
    """Track token usage across LLM calls."""

    def __init__(self):
        super().__init__()
        self.total_input_tokens = 0
        self.total_output_tokens = 0
        self.total_calls = 0
        self.model_name = ""
        self._input_chars_fallback = 0
        self._output_chars_fallback = 0
        self._saw_usage_metadata = False

    def on_chat_model_start(self, serialized, messages, **kwargs):
        try:
            for batch in messages or []:
                for msg in batch:
                    content = getattr(msg, "content", "")
                    if isinstance(content, list):
                        content = "".join(str(x) for x in content)
                    self._input_chars_fallback += len(str(content or ""))
        except Exception:
            pass

    def on_llm_start(self, serialized, prompts, **kwargs):
        try:
            for prompt in prompts or []:
                self._input_chars_fallback += len(str(prompt or ""))
        except Exception:
            pass

    def on_llm_new_token(self, token, **kwargs):
        try:
            if token:
                self._output_chars_fallback += len(str(token))
        except Exception:
            pass

    def on_llm_end(self, response, **kwargs):
        self.total_calls += 1
        try:
            if hasattr(response, "llm_output") and response.llm_output:
                usage = response.llm_output.get("token_usage", {})
                in_t, out_t = extract_usage_tokens(usage)
                self.total_input_tokens += in_t
                self.total_output_tokens += out_t
                if in_t or out_t:
                    self._saw_usage_metadata = True
                self.model_name = response.llm_output.get("model_name", self.model_name)
            if hasattr(response, "generations") and response.generations:
                for gen_list in response.generations:
                    for gen in gen_list:
                        in_t, out_t = extract_from_generation(gen)
                        self.total_input_tokens += in_t
                        self.total_output_tokens += out_t
                        if in_t or out_t:
                            self._saw_usage_metadata = True
        except Exception:
            pass

    def to_dict(self) -> Dict[str, Any]:
        input_tokens = self.total_input_tokens
        output_tokens = self.total_output_tokens
        if (input_tokens + output_tokens) == 0 and not self._saw_usage_metadata:
            input_tokens, output_tokens = estimate_tokens_from_chars(
                self._input_chars_fallback,
                self._output_chars_fallback,
            )
        return {
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "total_tokens": input_tokens + output_tokens,
            "llm_calls": self.total_calls,
            "model": self.model_name,
            "usage_source": "provider" if self._saw_usage_metadata else "estimated",
        }


_token_tracker = TokenUsageHandler()
_LangfuseCallbackHandler = None


def get_token_tracker() -> TokenUsageHandler:
    return _token_tracker


def reset_token_tracker():
    global _token_tracker
    _token_tracker = TokenUsageHandler()


def _get_langfuse_handler():
    """Lazily return a Langfuse callback handler, or None."""
    global _LangfuseCallbackHandler
    if _LangfuseCallbackHandler is None:
        try:
            from langfuse.langchain import CallbackHandler

            _LangfuseCallbackHandler = CallbackHandler
        except Exception:
            _LangfuseCallbackHandler = False
    if _LangfuseCallbackHandler is False:
        return None
    try:
        return _LangfuseCallbackHandler()
    except Exception:
        return None


GENERATOR_TOOLS = [
    list_dir,
    read_file,
    write_file,
    run_command,
    get_project_context,
    search_in_files,
    git_operations,
    find_and_replace,
    web_search,
]


def get_model(provider: str = "openai", temperature: float = 0):
    """Get LLM with token callbacks and optional Langfuse callback."""
    provider = os.getenv("DEFAULT_LLM_PROVIDER", provider)
    callbacks = [_token_tracker]

    if os.getenv("LANGFUSE_PUBLIC_KEY") and os.getenv("LANGFUSE_SECRET_KEY"):
        handler = _get_langfuse_handler()
        if handler:
            callbacks.append(handler)

    try:
        return get_llm(provider=provider, temperature=temperature, callbacks=callbacks)
    except Exception as e:
        print(f"[LLM] Error initializing {provider}: {e}. Fallback to OpenAI.")
        return get_llm(provider="openai", temperature=temperature, callbacks=callbacks)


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
        "run it",
        "execute it",
    ]
    return any(marker in clean for marker in markers)


def _needs_write_request(text: str) -> bool:
    if not text:
        return False
    clean = text.strip().lower()
    markers = [
        "create",
        "write",
        "save",
        "add file",
        "create file",
        "update file",
        "modify file",
    ]
    return any(marker in clean for marker in markers)


def _extract_target_file(text: str) -> Optional[str]:
    if not text:
        return None
    patterns = [
        r"(?:save(?:\s+it)?\s+(?:to|as|in)\s+)([^\s,;]+)",
        r"(?:create|write|add|update|modify)\s+(?:a\s+)?file\s+([^\s,;]+)",
        r"([A-Za-z0-9_\-./\\]+\.(?:py|js|ts|java|txt|md|json|yaml|yml|toml))",
    ]
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            value = match.group(1).strip().strip("'\"`")
            if value:
                return value
    return None


def _extract_code(content: str) -> str:
    if not content:
        return ""
    py_match = re.search(r"```python\s*(.*?)```", content, re.IGNORECASE | re.DOTALL)
    if py_match:
        return py_match.group(1).strip()
    js_match = re.search(r"```(?:javascript|js)\s*(.*?)```", content, re.IGNORECASE | re.DOTALL)
    if js_match:
        return js_match.group(1).strip()
    java_match = re.search(r"```java\s*(.*?)```", content, re.IGNORECASE | re.DOTALL)
    if java_match:
        return java_match.group(1).strip()
    any_match = re.search(r"```\s*(.*?)```", content, re.DOTALL)
    if any_match:
        return any_match.group(1).strip()
    return content.strip()


def _is_execution_success(result_text: str) -> bool:
    lower = (result_text or "").lower()
    if "execution successful" in lower:
        return True
    if "all tests passed" in lower:
        return True
    if "success" in lower and "failed" not in lower and "error" not in lower:
        return True
    return False


def _compact_feedback(text: str, max_chars: int = 1200) -> str:
    payload = str(text or "")
    if len(payload) <= max_chars:
        return payload
    head = payload[: max_chars // 2]
    tail = payload[-(max_chars // 2) :]
    return f"{head}\n...[truncated for token control]...\n{tail}"


def _detect_language(code: str, target_file: Optional[str]) -> str:
    if target_file:
        lower = target_file.lower()
        if lower.endswith(".py"):
            return "python"
        if lower.endswith(".js") or lower.endswith(".ts"):
            return "javascript"
        if lower.endswith(".java"):
            return "java"
        if lower.endswith(".sh"):
            return "shell"

    snippet = code.strip()
    if "public class " in snippet or "public static void main" in snippet:
        return "java"
    if "console.log(" in snippet or "function " in snippet:
        return "javascript"
    return "python"


def generator_node(state: AgentState) -> Dict[str, Any]:
    """Generator writes/fixes code and marks execution-ready only when asked."""
    messages = state["messages"]
    feedback = state.get("feedback")
    iterations = int(state.get("iterations", 0))

    last_user_msg = ""
    for msg in reversed(messages):
        if isinstance(msg, HumanMessage):
            last_user_msg = str(msg.content or "")
            break

    route, reason = classify_user_intent(last_user_msg)
    execution_requested = bool(state.get("execution_requested")) or _needs_execution_request(last_user_msg)
    write_requested = _needs_write_request(last_user_msg)

    # Deterministic write+execute path.
    if execution_requested and write_requested:
        model = get_model()
        prompt = [SystemMessage(content=DIRECT_CODE_PROMPT)] + messages
        if feedback:
            prompt.append(
                HumanMessage(
                    content=(
                        "Execution feedback:\n"
                        f"{feedback}\n\n"
                        "Fix the code and return only corrected code."
                    )
                )
            )
        response = model.invoke(prompt)
        generated_code = _extract_code(str(getattr(response, "content", "") or ""))
        target_file = state.get("target_file") or _extract_target_file(last_user_msg) or "generated_script.py"
        save_result = str(write_file.invoke({"path": target_file, "content": generated_code}))
        ready = AIMessage(content=f"{save_result}\n\nREADY_FOR_EXECUTION")
        return {
            "messages": [ready],
            "code": generated_code,
            "target_file": target_file,
            "execution_requested": True,
            "iterations": iterations + 1,
        }

    # Deterministic execute-only path.
    if execution_requested and not write_requested:
        model = get_model()
        prompt = [SystemMessage(content=DIRECT_CODE_PROMPT)] + messages
        if feedback:
            prompt.append(
                HumanMessage(
                    content=(
                        "Execution feedback:\n"
                        f"{feedback}\n\n"
                        "Fix the code and return only corrected code."
                    )
                )
            )
        response = model.invoke(prompt)
        generated_code = _extract_code(str(getattr(response, "content", "") or ""))
        ready = AIMessage(content=f"{generated_code}\n\nREADY_FOR_EXECUTION")
        return {
            "messages": [ready],
            "code": generated_code,
            "execution_requested": True,
            "iterations": iterations + 1,
        }

    # Chat shortcut.
    if route == "chat" and not feedback and iterations == 0:
        model = get_model()
        response = model.invoke([SystemMessage(content=CHAT_PROMPT)] + messages)
        return {"messages": [response], "iterations": iterations + 1, "execution_requested": False}

    # Non-tool direct path for knowledge/code when no execution requested.
    if not feedback and iterations == 0 and route in {"knowledge", "code"}:
        model = get_model()
        if route == "knowledge":
            response = model.invoke([SystemMessage(content=KNOWLEDGE_QA_PROMPT)] + messages)
        else:
            response = model.invoke([SystemMessage(content=DIRECT_CODE_PROMPT)] + messages)
        return {"messages": [response], "iterations": iterations + 1, "execution_requested": False}

    # Deterministic web lookup.
    if not feedback and iterations == 0 and route == "tooling" and reason == "live_web_lookup_markers":
        search_results = web_search.invoke({"query": last_user_msg, "max_results": 5})
        if str(search_results).lower().startswith("error:"):
            response = AIMessage(
                content=(
                    "Web search is currently unavailable. "
                    f"{search_results}"
                )
            )
            return {"messages": [response], "iterations": iterations + 1, "execution_requested": False}

        model = get_model()
        response = model.invoke([
            SystemMessage(
                content=(
                    "You are a factual assistant. Use the provided web search results "
                    "to answer the user directly and concisely. "
                    "If the exact answer is missing, say so clearly."
                )
            ),
            HumanMessage(
                content=(
                    f"User question:\n{last_user_msg}\n\n"
                    f"Web search results:\n{search_results}\n"
                )
            ),
        ])
        return {"messages": [response], "iterations": iterations + 1, "execution_requested": False}

    # Full coding/tool path.
    model = get_model().bind_tools(GENERATOR_TOOLS)
    prompt = [SystemMessage(content=GENERATOR_PROMPT)] + messages
    if feedback:
        prompt.append(HumanMessage(content=f"Execution feedback:\n{feedback}\n\nFix the code."))
    response = model.invoke(prompt)
    return {"messages": [response], "iterations": iterations + 1, "execution_requested": execution_requested}


def executor_node(state: AgentState) -> Dict[str, Any]:
    """Deterministic executor: run code directly, no executor LLM/tool loop."""
    code_to_run = str(state.get("code") or "").strip()
    target_file = state.get("target_file")
    attempts = int(state.get("execution_attempts", 0)) + 1

    if not code_to_run:
        no_code_msg = "No generated code available to execute. Please generate code first."
        return {
            "messages": [AIMessage(content=no_code_msg)],
            "feedback": _compact_feedback(no_code_msg),
            "execution_result": _compact_feedback(no_code_msg),
            "success": False,
            "execution_attempts": attempts,
        }

    if not sandbox.is_available():
        skip_msg = (
            "SANDBOX_UNAVAILABLE: Docker sandbox is not running, so execution is skipped. "
            "Start Docker to enable execute/test tools."
        )
        logger.warning("sandbox_unavailable_execution_skipped", reason="docker_not_available")
        return {
            "messages": [AIMessage(content=skip_msg)],
            "feedback": _compact_feedback(skip_msg),
            "execution_result": _compact_feedback(skip_msg),
            "success": True,
            "execution_attempts": attempts,
        }

    language = _detect_language(code_to_run, target_file)
    if language == "python":
        execution_result = str(execute_python_code.invoke({"code": code_to_run}))
    elif language == "javascript":
        execution_result = str(execute_javascript_code.invoke({"code": code_to_run}))
    elif language == "java":
        execution_result = str(execute_java_code.invoke({"code": code_to_run}))
    else:
        execution_result = str(execute_shell_command.invoke({"command": code_to_run}))

    success = _is_execution_success(execution_result)
    if success:
        message = execution_result
    else:
        message = f"{execution_result}\n\nExecution failed. Regenerate and retry."

    return {
        "messages": [AIMessage(content=message)],
        "feedback": _compact_feedback(message),
        "execution_result": _compact_feedback(execution_result),
        "success": success,
        "execution_attempts": attempts,
    }


def create_graph():
    """Build Generator -> Executor graph with minimal deterministic execution routing."""
    workflow = StateGraph(AgentState)

    workflow.add_node("generator", generator_node)
    workflow.add_node("executor", executor_node)
    workflow.add_node("generator_tools", ToolNode(GENERATOR_TOOLS))

    workflow.set_entry_point("generator")

    def route_generator(state):
        last = state["messages"][-1]
        if hasattr(last, "tool_calls") and last.tool_calls:
            return "generator_tools"
        if "READY_FOR_EXECUTION" in str(last.content) and state.get("execution_requested"):
            return "executor"
        if int(state.get("iterations", 0)) >= int(state.get("max_iterations", 10)):
            return END
        return END

    workflow.add_conditional_edges(
        "generator",
        route_generator,
        {
            "generator_tools": "generator_tools",
            "executor": "executor",
            END: END,
        },
    )
    workflow.add_edge("generator_tools", "generator")

    def route_executor(state):
        if state.get("success"):
            return END
        if int(state.get("execution_attempts", 0)) >= 3:
            return END
        return "generator"

    workflow.add_conditional_edges(
        "executor",
        route_executor,
        {
            "generator": "generator",
            END: END,
        },
    )

    return workflow.compile()
