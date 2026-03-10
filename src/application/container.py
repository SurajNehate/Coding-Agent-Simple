"""Application dependency container (single wiring point)."""

from dataclasses import dataclass
import time
import structlog

from src.application.config import AppConfig
from src.application.contracts import ExecutionBackend
from src.application.provider_registry import ProviderRegistry
from src.application.agent_service import ApplicationAgentService
from src.application.task_dto import TaskExecutionParams
from src.application.execution_backend import create_execution_backend
from src.application.rag_use_case import init_rag_documents, query_rag_context
from src.application.storage_use_case import get_storage_status
from src.application.readiness_use_case import get_readiness_status
from src.infrastructure.sandbox.docker_manager import sandbox

logger = structlog.get_logger()


@dataclass(frozen=True)
class AppContainer:
    config: AppConfig
    providers: ProviderRegistry
    execution_backend: ExecutionBackend
    agent_service: ApplicationAgentService

    @staticmethod
    def from_env() -> "AppContainer":
        config = AppConfig.from_env()
        providers = ProviderRegistry.from_config(config)
        execution_backend = create_execution_backend(
            mode=config.execution_mode,
            vector_store=providers.vector,
        )
        agent_service = ApplicationAgentService(
            execution_backend=execution_backend,
            vector_store=providers.vector,
            timeout_seconds=config.agent_timeout_seconds,
            max_tokens=config.agent_max_tokens,
        )
        return AppContainer(
            config=config,
            providers=providers,
            execution_backend=execution_backend,
            agent_service=agent_service,
        )

    def run_agent_task(self, task: str, provider: str, max_iters: int, use_rag: bool):
        debug_enabled = self.config.graph_debug_enabled
        debug_start = time.perf_counter()
        if debug_enabled:
            logger.info(
                "graph_debug_start",
                execution_mode=self.config.execution_mode,
                app_profile=self.config.app_profile,
                provider=provider,
                max_iters=max_iters,
                use_rag=use_rag,
            )
        return self.agent_service.run(
            task=task,
            provider=provider,
            max_iters=max_iters,
            use_rag=use_rag,
            on_success=(
                (lambda result: logger.info(
                    "graph_debug_end",
                    execution_mode=self.config.execution_mode,
                    app_profile=self.config.app_profile,
                    duration_sec=round(time.perf_counter() - debug_start, 4),
                    token_total=int((result.token_usage or {}).get("total_tokens", 0)),
                    route=getattr(result, "route", "unknown"),
                ))
                if debug_enabled
                else None
            ),
            on_error=(
                (lambda err: logger.warning(
                    "graph_debug_error",
                    execution_mode=self.config.execution_mode,
                    app_profile=self.config.app_profile,
                    duration_sec=round(time.perf_counter() - debug_start, 4),
                    error=str(err),
                ))
                if debug_enabled
                else None
            ),
        )

    def resolve_task_params(
        self,
        task: str,
        provider: str | None,
        max_iters: int | None,
        use_rag: bool | None,
    ) -> TaskExecutionParams:
        """
        Centralized default resolution so interfaces don't duplicate runtime logic.
        """
        return TaskExecutionParams(
            task=task,
            provider=provider or self.config.default_llm_provider,
            max_iters=max_iters or self.config.max_iterations,
            use_rag=bool(use_rag),
        )

    def run_task(self, params: TaskExecutionParams):
        return self.run_agent_task(
            task=params.task,
            provider=params.provider,
            max_iters=params.max_iters,
            use_rag=params.use_rag,
        )

    def submit_agent_task(self, task: str, provider: str, max_iters: int, use_rag: bool) -> dict:
        return self.agent_service.submit(
            task=task,
            provider=provider,
            max_iters=max_iters,
            use_rag=use_rag,
        )

    def submit_task(self, params: TaskExecutionParams) -> dict:
        return self.submit_agent_task(
            task=params.task,
            provider=params.provider,
            max_iters=params.max_iters,
            use_rag=params.use_rag,
        )

    def astream_agent_task(self, task: str, provider: str, max_iters: int, use_rag: bool):
        return self.agent_service.astream(task=task, provider=provider, max_iters=max_iters, use_rag=use_rag)

    def stream_task(self, params: TaskExecutionParams):
        return self.astream_agent_task(
            task=params.task,
            provider=params.provider,
            max_iters=params.max_iters,
            use_rag=params.use_rag,
        )

    def init_rag_documents(self, docs_dir: str):
        return init_rag_documents(docs_dir, vector_store=self.providers.vector)

    def query_rag_context(self, query: str, k: int = 3, max_chars: int = 1200):
        return query_rag_context(
            query=query,
            vector_store=self.providers.vector,
            k=k,
            max_chars=max_chars,
        )

    def get_storage_status(self):
        return get_storage_status(
            self.config,
            memory_store=self.providers.memory,
            vector_store=self.providers.vector,
        )

    def get_readiness_status(self):
        status = get_readiness_status(
            memory_store=self.providers.memory,
            vector_store=self.providers.vector,
            sandbox=sandbox,
        )
        status["execution_backend"] = {
            "ready": True,
            "mode": self.config.execution_mode,
            "details": "background stub does not require external worker in Phase 4.1",
        }
        return status
