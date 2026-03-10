"""Shared response/data models across interface adapters."""

from typing import Optional
from pydantic import BaseModel


class Token(BaseModel):
    access_token: str
    token_type: str


class TaskResponse(BaseModel):
    task_id: str
    status: str
    message: str
    result: Optional[str] = None
    rag_status: Optional[str] = None
    rag_message: Optional[str] = None


class TaskStatusResponse(BaseModel):
    task_id: str
    status: str
    result: Optional[str] = None
    error: Optional[str] = None
    created_at: str
    updated_at: str


class StreamChunkResponse(BaseModel):
    type: str
    content: str
    done: bool = False
    route: Optional[str] = None
    route_reason: Optional[str] = None
    rag_status: Optional[str] = None
    rag_message: Optional[str] = None
    token_usage: Optional[dict] = None


class TaskSubmissionResponse(BaseModel):
    task_id: str
    status: str
    mode: str
    message: str
    created_at: str
