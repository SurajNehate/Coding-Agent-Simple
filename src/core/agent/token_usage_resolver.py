"""Provider-agnostic token usage extraction helpers."""

from typing import Any, Tuple


def extract_usage_tokens(usage: dict) -> Tuple[int, int]:
    """Normalize common usage key patterns to (input_tokens, output_tokens)."""
    if not isinstance(usage, dict):
        return (0, 0)
    input_tokens = (
        usage.get("prompt_tokens")
        or usage.get("input_tokens")
        or usage.get("input")
        or 0
    )
    output_tokens = (
        usage.get("completion_tokens")
        or usage.get("output_tokens")
        or usage.get("output")
        or 0
    )
    return (int(input_tokens or 0), int(output_tokens or 0))


def extract_from_generation(gen: Any) -> Tuple[int, int]:
    """
    Extract usage from a single generation object across common LangChain/provider shapes.
    Returns aggregated (input_tokens, output_tokens) for that generation.
    """
    total_in = 0
    total_out = 0

    try:
        generation_info = getattr(gen, "generation_info", None) or {}
        usage_meta = generation_info.get("usage_metadata", {})
        if usage_meta:
            in_t, out_t = extract_usage_tokens(usage_meta)
            total_in += in_t
            total_out += out_t
    except Exception:
        pass

    try:
        message = getattr(gen, "message", None)
        if message is not None:
            msg_usage = getattr(message, "usage_metadata", None) or {}
            if msg_usage:
                in_t, out_t = extract_usage_tokens(msg_usage)
                total_in += in_t
                total_out += out_t

            resp_meta = getattr(message, "response_metadata", None) or {}
            for key in ("token_usage", "usage", "usage_metadata"):
                candidate = resp_meta.get(key, {})
                if candidate:
                    in_t, out_t = extract_usage_tokens(candidate)
                    total_in += in_t
                    total_out += out_t
    except Exception:
        pass

    return (total_in, total_out)


def estimate_tokens_from_chars(input_chars: int, output_chars: int) -> Tuple[int, int]:
    """Simple fallback estimate: ~1 token ~= 4 chars."""
    return (int(max(input_chars, 0) / 4), int(max(output_chars, 0) / 4))
