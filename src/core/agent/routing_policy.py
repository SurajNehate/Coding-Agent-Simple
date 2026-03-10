"""Deterministic routing policy for agent intent classification."""

from typing import Tuple

_TASK_KEYWORDS = {
    "create", "write", "build", "make", "implement", "generate", "code",
    "fix", "debug", "refactor", "modify", "update", "change", "edit",
    "delete", "remove", "add", "install", "run", "execute", "test",
    "deploy", "analyze", "scan", "search", "find", "replace", "read",
    "file", "directory", "folder", "function", "class", "module",
    "api", "server", "database", "script", "program", "app",
    "error", "bug", "issue", "crash", "exception", "traceback",
    "import", "package", "dependency", "pip", "npm", "git",
    "python", "javascript", "java", "html", "css", "sql",
    "project", "structure", "architecture", "config", "setup",
    "list", "show", "print", "log", "save", "load", "parse",
}


def _is_conversational(text: str) -> bool:
    if not text:
        return True
    clean = text.strip().lower()
    if len(clean.split()) <= 3:
        words = set(clean.replace("?", "").replace("!", "").replace(".", "").split())
        if not words & _TASK_KEYWORDS:
            return True
    chat_patterns = [
        "hello", "hi ", "hi!", "hey", "howdy", "greetings",
        "good morning", "good afternoon", "good evening",
        "thank", "thanks", "thx", "ty",
        "who are you", "what are you", "what can you do",
        "how are you", "what's up", "whats up",
        "nice", "cool", "great", "awesome", "ok", "okay",
        "yes", "no", "sure", "nope", "yep", "yeah",
        "explain", "tell me about", "describe", "what is",
    ]
    for pat in chat_patterns:
        if clean.startswith(pat) or clean == pat.rstrip():
            remainder_words = set(clean[len(pat):].strip().replace("?", "").split())
            if not remainder_words & _TASK_KEYWORDS:
                return True
    return False


def _wants_file_operations(text: str) -> bool:
    if not text:
        return False
    clean = text.strip().lower()
    file_intent_markers = [
        "create file", "write file", "save file", "add file",
        "modify file", "edit file", "update file", "change file",
        "replace in", "apply patch", "patch file",
        "in project", "in this project", "in repo", "in repository",
        "modify project", "update project", "refactor project",
    ]
    if any(marker in clean for marker in file_intent_markers):
        return True
    path_tokens = [".py", ".js", ".ts", ".java", ".md", ".json", ".yml", ".yaml", ".toml", "/", "\\"]
    return any(token in clean for token in path_tokens)


def _is_coding_request(text: str) -> bool:
    if not text:
        return False
    clean = text.strip().lower()
    coding_markers = [
        "write code", "write a program", "create a program", "generate code",
        "implement", "function", "class", "script", "debug", "fix bug",
        "refactor", "algorithm", "python", "javascript", "java", "sql",
        "compile", "run tests", "unit test", "api endpoint",
    ]
    return any(marker in clean for marker in coding_markers)


def _is_knowledge_question(text: str) -> bool:
    if not text:
        return False
    clean = text.strip().lower()
    if _is_coding_request(clean):
        return False
    question_starts = ("who", "what", "when", "where", "why", "how", "which", "tell me")
    knowledge_markers = [
        "ceo", "founder", "employee", "policy", "company", "management",
        "size", "headquarters", "office", "revenue", "kpi", "team",
        "details", "profile", "organization",
    ]
    return clean.startswith(question_starts) or any(marker in clean for marker in knowledge_markers)


def _needs_live_web_lookup(text: str) -> bool:
    if not text:
        return False
    clean = text.strip().lower()
    live_markers = [
        "current date",
        "current time",
        "today's date",
        "todays date",
        "today",
        "latest",
        "news",
        "right now",
        "as of now",
        "web search",
        "look up",
    ]
    return any(marker in clean for marker in live_markers)


def classify_user_intent(text: str) -> Tuple[str, str]:
    """Return (route, reason) where route in {chat, knowledge, code, tooling}."""
    if _needs_live_web_lookup(text):
        return ("tooling", "live_web_lookup_markers")
    if _is_conversational(text):
        return ("chat", "conversational_pattern")
    if _wants_file_operations(text):
        return ("tooling", "explicit_file_or_project_intent")
    if _is_knowledge_question(text):
        return ("knowledge", "knowledge_markers")
    if _is_coding_request(text):
        return ("code", "coding_markers")
    return ("chat", "default_fallback")
