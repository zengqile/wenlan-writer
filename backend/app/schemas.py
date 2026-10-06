from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    conversation_id: str | None = None
    content: str = Field(min_length=4, max_length=4000)
    genre: str = "auto"
    tone: str = ""
    length: int = Field(default=1200, ge=400, le=4000)
    use_materials: bool = True


class DocumentCreate(BaseModel):
    title: str = Field(min_length=2, max_length=120)
    content: str = Field(min_length=20, max_length=30000)
    genre: str = "reference"
    tags: list[str] = Field(default_factory=list, max_length=8)


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=300)
    top_k: int = Field(default=6, ge=1, le=12)


class ApiMessage(BaseModel):
    message: str
    detail: dict[str, Any] | None = None
