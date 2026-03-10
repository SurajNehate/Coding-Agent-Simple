"""FastAPI interface layer (thin adapter) for the coding agent."""

import uuid
import time
import os
import json
from datetime import datetime
from typing import Optional, Literal
from collections import defaultdict, deque

import structlog
from fastapi import Depends, FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect, status
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pydantic import BaseModel, Field

from src.interfaces.common.bootstrap import create_container
from src.application.auth_service import (
    get_password_hash,
    authenticate_user,
    create_access_token,
    token_username,
)
from src.infrastructure.observability.metrics import metrics_collector
from src.infrastructure.persistence.postgres import memory_manager
from src.interfaces.common.response_models import (
    Token,
    TaskResponse,
    TaskStatusResponse,
    TaskSubmissionResponse,
)

container = create_container()
logger = structlog.get_logger()
_rate_limit_buckets: dict[str, deque[float]] = defaultdict(deque)

# FastAPI app
app = FastAPI(
    title="Coding Agent API",
    description="AI coding agent API gateway",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=container.config.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="api/v1/auth/token")


@app.middleware("http")
async def request_logging_middleware(request: Request, call_next):
    """Structured request logging with request/session context."""
    request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
    user_id = request.headers.get("X-User-ID", "unknown")
    session_id = request.headers.get("X-Session-ID", "unknown")
    start = time.perf_counter()

    logger.info(
        "request_started",
        request_id=request_id,
        method=request.method,
        path=request.url.path,
        user_id=user_id,
        session_id=session_id,
    )

    # Lightweight in-memory rate limiting (developer-friendly, single-process).
    if container.config.rate_limit_enabled:
        client_ip = request.client.host if request.client else "unknown"
        bucket_key = f"{client_ip}:{request.url.path}"
        bucket = _rate_limit_buckets[bucket_key]
        now_ts = time.time()
        window_start = now_ts - container.config.rate_limit_window_seconds
        while bucket and bucket[0] < window_start:
            bucket.popleft()
        if len(bucket) >= container.config.rate_limit_requests:
            logger.warning(
                "rate_limit_exceeded",
                request_id=request_id,
                ip=client_ip,
                path=request.url.path,
                user_id=user_id,
                session_id=session_id,
                limit=container.config.rate_limit_requests,
                window_seconds=container.config.rate_limit_window_seconds,
            )
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=(
                    "Rate limit exceeded. "
                    f"Allowed {container.config.rate_limit_requests} requests per "
                    f"{container.config.rate_limit_window_seconds}s."
                ),
            )
        bucket.append(now_ts)

    try:
        response = await call_next(request)
    except Exception as e:
        duration = time.perf_counter() - start
        logger.error(
            "request_failed",
            request_id=request_id,
            method=request.method,
            path=request.url.path,
            duration=round(duration, 4),
            user_id=user_id,
            session_id=session_id,
            error=str(e),
        )
        raise

    duration = time.perf_counter() - start
    response.headers["X-Request-ID"] = request_id
    logger.info(
        "request_completed",
        request_id=request_id,
        method=request.method,
        path=request.url.path,
        status_code=response.status_code,
        duration=round(duration, 4),
        user_id=user_id,
        session_id=session_id,
    )
    return response


class TokenData(BaseModel):
    username: Optional[str] = None


class User(BaseModel):
    username: str
    email: Optional[str] = None
    full_name: Optional[str] = None
    disabled: Optional[bool] = None


class UserInDB(User):
    hashed_password: str


class TaskRequest(BaseModel):
    task: str = Field(..., min_length=3, max_length=5000, description="The coding task to execute")
    user_id: str = Field(default="default_user", min_length=1, max_length=128, description="User ID for tracking")
    session_id: Optional[str] = Field(None, description="Session ID for conversation continuity")
    project_path: str = Field(default=".", description="Project directory path")
    use_rag: bool = Field(default=True, description="Enable RAG context enhancement")
    streaming: bool = Field(default=False, description="Enable token streaming output")
    provider: Literal["openai", "groq", "ollama", "anthropic"] = Field(default="openai", description="LLM provider")
    max_iterations: int = Field(default=10, ge=1, le=30, description="Maximum agent iterations")


fake_users_db = {
    "admin": {
        "username": "admin",
        "full_name": "Admin User",
        "email": "admin@example.com",
        "hashed_password": get_password_hash("admin"),
        "disabled": False,
    }
}


async def get_current_user(token: str = Depends(oauth2_scheme)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    username = token_username(container.config, token)
    if username is None:
        raise credentials_exception
    token_data = TokenData(username=username)
    user_dict = fake_users_db.get(token_data.username)
    user = UserInDB(**user_dict) if user_dict else None
    if user is None:
        raise credentials_exception
    return user


async def get_current_active_user(current_user: User = Depends(get_current_user)):
    if current_user.disabled:
        raise HTTPException(status_code=400, detail="Inactive user")
    return current_user


@app.get("/")
async def root():
    return {"message": "Coding Agent API", "version": "1.0.0", "docs": "/docs"}


@app.get("/api/v1/health")
async def health_check():
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "services": {"api": "up"},
        "env": container.config.app_env,
    }


@app.get("/api/v1/ready")
async def readiness_check():
    """Dependency readiness with detailed status for ops and debugging."""
    status = container.get_readiness_status()
    return {
        "status": "ready" if status.get("ready") else "not_ready",
        "timestamp": datetime.utcnow().isoformat(),
        "details": status,
        "env": container.config.app_env,
    }


@app.post("/api/v1/auth/token", response_model=Token)
async def login(form_data: OAuth2PasswordRequestForm = Depends()):
    logger.info("audit_auth_attempt", username=form_data.username)
    user = authenticate_user(fake_users_db, form_data.username, form_data.password)
    if not user:
        logger.warning("audit_auth_failed", username=form_data.username)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token = create_access_token(container.config, data={"sub": user["username"]})
    logger.info("audit_auth_success", username=user["username"])
    return {"access_token": access_token, "token_type": "bearer"}


@app.post("/api/v1/tasks", response_model=TaskResponse)
async def submit_task(request: TaskRequest, current_user: User = Depends(get_current_active_user)):
    if request.streaming:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Use /api/v1/tasks/stream for streaming responses.",
        )
    task_id = str(uuid.uuid4())
    logger.info(
        "audit_task_submitted",
        task_id=task_id,
        auth_user=current_user.username,
        user_id=request.user_id,
        provider=request.provider,
        use_rag=request.use_rag,
    )

    start = datetime.utcnow()
    metrics_collector.record_request(request.user_id, "submitted", 0)

    try:
        params = container.resolve_task_params(
            task=request.task,
            provider=request.provider,
            max_iters=request.max_iterations,
            use_rag=request.use_rag,
        )
        result = container.run_task(params)
        logger.info(
            "task_routing_decision",
            task_id=task_id,
            user_id=request.user_id,
            route=result.route,
            route_reason=result.route_reason,
            rag_status=result.rag_status,
            rag_message=result.rag_message,
        )
        duration = (datetime.utcnow() - start).total_seconds()
        metrics_collector.record_request(request.user_id, "completed", duration)
        logger.info(
            "audit_task_completed",
            task_id=task_id,
            auth_user=current_user.username,
            user_id=request.user_id,
            duration=round(duration, 4),
            route=result.route,
            rag_status=result.rag_status,
        )
        return TaskResponse(
            task_id=task_id,
            status="completed",
            message="Task executed successfully",
            result=result.response,
            rag_status=result.rag_status,
            rag_message=result.rag_message,
        )
    except Exception as e:
        duration = (datetime.utcnow() - start).total_seconds()
        metrics_collector.record_request(request.user_id, "failed", duration)
        logger.error(
            "audit_task_failed",
            task_id=task_id,
            auth_user=current_user.username,
            user_id=request.user_id,
            duration=round(duration, 4),
            error=str(e),
        )
        return TaskResponse(
            task_id=task_id,
            status="failed",
            message=f"Task execution failed: {e}",
            result=None,
            rag_status="error",
            rag_message="Task failed before RAG completion.",
        )


@app.post("/api/v1/tasks/submit", response_model=TaskSubmissionResponse)
async def submit_task_async(request: TaskRequest, current_user: User = Depends(get_current_active_user)):
    """
    Fire-and-poll submission endpoint.
    - sync mode: returns not_supported
    - background_stub mode: returns pending stub task
    """
    if request.streaming:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Streaming requests should use /api/v1/tasks/stream.",
        )

    params = container.resolve_task_params(
        task=request.task,
        provider=request.provider,
        max_iters=request.max_iterations,
        use_rag=request.use_rag,
    )
    submission = container.submit_task(params)
    logger.info(
        "audit_task_submitted_async",
        auth_user=current_user.username,
        user_id=request.user_id,
        provider=request.provider,
        execution_mode=container.config.execution_mode,
        submission_status=submission.get("status"),
        task_id=submission.get("task_id"),
    )
    return TaskSubmissionResponse(**submission)


@app.post("/api/v1/tasks/stream")
async def submit_task_stream(request: TaskRequest, current_user: User = Depends(get_current_active_user)):
    if not request.streaming:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Set request.streaming=true for streaming endpoint.",
        )
    if os.getenv("ENABLE_STREAMING", "false").lower() != "true":
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Streaming is disabled. Set ENABLE_STREAMING=true.",
        )

    task_id = str(uuid.uuid4())
    logger.info(
        "audit_task_stream_submitted",
        task_id=task_id,
        auth_user=current_user.username,
        user_id=request.user_id,
        provider=request.provider,
        use_rag=request.use_rag,
    )

    async def event_generator():
        start = datetime.utcnow()
        metrics_collector.record_request(request.user_id, "submitted", 0)
        try:
            params = container.resolve_task_params(
                task=request.task,
                provider=request.provider,
                max_iters=request.max_iterations,
                use_rag=request.use_rag,
            )
            async for chunk in container.stream_task(params):
                payload = {
                    "task_id": task_id,
                    "type": chunk.type,
                    "content": chunk.content,
                    "done": chunk.done,
                    "route": chunk.route,
                    "route_reason": chunk.route_reason,
                    "rag_status": chunk.rag_status,
                    "rag_message": chunk.rag_message,
                    "token_usage": chunk.token_usage,
                }
                yield f"event: chunk\ndata: {json.dumps(payload)}\n\n"

            duration = (datetime.utcnow() - start).total_seconds()
            metrics_collector.record_request(request.user_id, "completed", duration)
            logger.info(
                "audit_task_stream_completed",
                task_id=task_id,
                auth_user=current_user.username,
                user_id=request.user_id,
                duration=round(duration, 4),
            )
            yield "event: done\ndata: {}\n\n"
        except Exception as e:
            duration = (datetime.utcnow() - start).total_seconds()
            metrics_collector.record_request(request.user_id, "failed", duration)
            logger.error(
                "audit_task_stream_failed",
                task_id=task_id,
                auth_user=current_user.username,
                user_id=request.user_id,
                duration=round(duration, 4),
                error=str(e),
            )
            err_payload = {"task_id": task_id, "type": "error", "content": str(e), "done": True}
            yield f"event: error\ndata: {json.dumps(err_payload)}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@app.get("/api/v1/tasks/{task_id}", response_model=TaskStatusResponse)
async def get_task_status(task_id: str, current_user: User = Depends(get_current_active_user)):
    now = datetime.utcnow().isoformat()
    return TaskStatusResponse(
        task_id=task_id,
        status="completed",
        result="Use POST /api/v1/tasks for direct execution response.",
        created_at=now,
        updated_at=now,
    )


@app.get("/api/v1/sessions")
async def list_sessions(user_id: str, limit: int = 10, current_user: User = Depends(get_current_active_user)):
    try:
        sessions = memory_manager.get_user_sessions(user_id, limit=limit)
        return {
            "status": "success",
            "sessions": [
                {
                    "id": s.id,
                    "user_id": s.user_id,
                    "created_at": s.created_at.isoformat(),
                    "updated_at": s.updated_at.isoformat(),
                    "metadata": s.session_metadata,
                }
                for s in sessions
            ],
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/metrics")
async def get_metrics():
    return metrics_collector.get_metrics().decode("utf-8")


@app.websocket("/api/v1/stream")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    try:
        while True:
            data = await websocket.receive_text()
            await websocket.send_text(f"Received: {data}")
    except WebSocketDisconnect:
        pass


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
