from __future__ import annotations

from typing import Any, TypedDict


class WritingState(TypedDict, total=False):
    tenant_id: str
    tenant_name: str
    conversation_id: str
    topic: str
    genre: str
    genre_resolved: str
    tone: str
    length: int
    use_materials: bool
    framework: dict[str, Any]
    gather: dict[str, Any]
    draft: str
    validation: dict[str, Any]
    final_text: str
    trace: list[dict[str, Any]]
