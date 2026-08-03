from pydantic import BaseModel, Field, field_validator
from typing import Optional, List
from enum import Enum


class ModelID(str, Enum):
    AMY = "amy"
    ANTHOS = "anthos"
    NIA = "nia"


class Message(BaseModel):
    role: str
    content: str

    @field_validator("role")
    @classmethod
    def role_allowlist(cls, v: str) -> str:
        if v not in {"user", "assistant", "system"}:
            raise ValueError("Invalid role.")
        return v

    @field_validator("content")
    @classmethod
    def content_length(cls, v: str) -> str:
        if len(v) > 32_000:
            raise ValueError("Message content too long.")
        return v


class ChatRequest(BaseModel):
    model: ModelID
    messages: List[Message]
    conversation_id: Optional[str] = None
    stream: bool = True
    tools: List[str] = Field(default_factory=list)

    @field_validator("tools")
    @classmethod
    def tools_allowlist(cls, v: List[str]) -> List[str]:
        allowed = {"web_search", "moltbook", "vision"}
        bad = set(v) - allowed
        if bad:
            raise ValueError(f"Unknown tools: {bad}")
        return v

    @field_validator("messages")
    @classmethod
    def messages_not_empty(cls, v: List[Message]) -> List[Message]:
        if not v:
            raise ValueError("messages must not be empty.")
        if len(v) > 200:
            raise ValueError("Too many messages in context.")
        return v
