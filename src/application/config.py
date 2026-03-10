"""Centralized runtime configuration for all interfaces."""

from dataclasses import dataclass
import os
from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class AppConfig:
    app_profile: str
    app_env: str
    default_llm_provider: str
    max_iterations: int
    rag_enabled_by_default: bool
    # Phase 4.1: keeps execution strategy configurable without changing interfaces.
    execution_mode: str
    cors_origins: list[str]
    database_url: str
    qdrant_url: str
    jwt_secret_key: str
    jwt_algorithm: str
    jwt_expire_minutes: int
    rate_limit_enabled: bool
    rate_limit_requests: int
    rate_limit_window_seconds: int
    agent_timeout_seconds: int
    agent_max_tokens: int
    langgraph_debug: bool

    @staticmethod
    def from_env() -> "AppConfig":
        raw_origins = os.getenv("CORS_ORIGINS", "")
        if raw_origins:
            cleaned = raw_origins.strip().strip("[]")
            origins = [x.strip().strip("'\"") for x in cleaned.split(",") if x.strip()]
        else:
            origins = ["http://localhost:3000", "http://localhost:8000", "http://localhost:8501"]

        profile = os.getenv("APP_PROFILE", "learning").lower()
        profile_defaults = {
            "learning": {"max_iterations": 8, "rag_enabled_by_default": True},
            "local_prod_like": {"max_iterations": 10, "rag_enabled_by_default": True},
            "prod": {"max_iterations": 12, "rag_enabled_by_default": True},
        }
        defaults = profile_defaults.get(profile, profile_defaults["learning"])

        # Phase 4.1 execution mode.
        # Keep this small and explicit for learner clarity.
        # Current allowed values:
        # - sync: current blocking execution (default)
        # - background_stub: placeholder for future queue backend
        raw_execution_mode = os.getenv("EXECUTION_MODE", "sync").strip().lower()
        allowed_execution_modes = {"sync", "background_stub"}
        if raw_execution_mode not in allowed_execution_modes:
            print(
                f"Warning: Invalid EXECUTION_MODE='{raw_execution_mode}'. "
                "Falling back to 'sync'."
            )
            execution_mode = "sync"
        else:
            execution_mode = raw_execution_mode

        return AppConfig(
            app_profile=profile,
            app_env=os.getenv("APP_ENV", "dev").lower(),
            default_llm_provider=os.getenv("DEFAULT_LLM_PROVIDER", "openai"),
            max_iterations=int(os.getenv("MAX_ITERATIONS", str(defaults["max_iterations"]))),
            rag_enabled_by_default=os.getenv(
                "USE_RAG_DEFAULT",
                str(defaults["rag_enabled_by_default"]).lower(),
            ).lower() == "true",
            execution_mode=execution_mode,
            cors_origins=origins,
            database_url=os.getenv("DATABASE_URL", "sqlite:///data/conversations.db"),
            qdrant_url=os.getenv("QDRANT_URL", ""),
            jwt_secret_key=os.getenv("JWT_SECRET_KEY", "your-secret-key-change-in-production"),
            jwt_algorithm=os.getenv("JWT_ALGORITHM", "HS256"),
            jwt_expire_minutes=int(os.getenv("JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "30")),
            rate_limit_enabled=os.getenv("RATE_LIMIT_ENABLED", "true").lower() == "true",
            rate_limit_requests=int(os.getenv("RATE_LIMIT_REQUESTS", "120")),
            rate_limit_window_seconds=int(os.getenv("RATE_LIMIT_WINDOW_SECONDS", "60")),
            agent_timeout_seconds=int(os.getenv("AGENT_TIMEOUT_SECONDS", "120")),
            agent_max_tokens=int(os.getenv("AGENT_MAX_TOKENS", "12000")),
            langgraph_debug=os.getenv("LANGGRAPH_DEBUG", "false").lower() == "true",
        )

    @property
    def is_learning(self) -> bool:
        return self.app_profile == "learning"

    @property
    def is_local_prod_like(self) -> bool:
        return self.app_profile == "local_prod_like"

    @property
    def is_prod(self) -> bool:
        return self.app_profile == "prod"

    @property
    def graph_debug_enabled(self) -> bool:
        """
        Phase 4.3 profile-gated graph debug mode.
        Enabled only for learning/local_prod_like when explicitly requested.
        """
        if not self.langgraph_debug:
            return False
        return self.app_profile in {"learning", "local_prod_like"}
