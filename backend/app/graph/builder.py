from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field
from typing import Any, Callable

from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph

from ..services.llm import LLMClient
from ..text import char_count
from .framework import build_framework
from .materials import compose_draft, gather_materials
from .state import WritingState
from .validation import validate_draft

STAGE_META = {
    "framework": {"label": "搭框架", "index": 1, "hint": "识别文种 · 生成结构"},
    "materials": {"label": "找素材", "index": 2, "hint": "混合检索 · 组织初稿"},
    "validation": {"label": "做校验", "index": 3, "hint": "规则脚本 · 模型自测"},
}


@dataclass
class StageEmitter:
    emit: Callable[[dict[str, Any]], None]
    trace: list[dict[str, Any]] = field(default_factory=list)

    def start(self, node: str, message: str) -> float:
        started = time.perf_counter()
        payload = {
            "type": "stage",
            "node": node,
            **STAGE_META[node],
            "status": "running",
            "message": message,
        }
        self.emit(payload)
        return started

    def done(
        self,
        node: str,
        *,
        started: float,
        summary: str,
        detail: dict[str, Any] | None = None,
    ) -> None:
        elapsed = int((time.perf_counter() - started) * 1000)
        payload = {
            "type": "stage",
            "node": node,
            **STAGE_META[node],
            "status": "done",
            "summary": summary,
            "detail": detail or {},
            "elapsed_ms": elapsed,
        }
        self.trace.append(payload)
        self.emit(payload)

    def warn(self, node: str, message: str) -> None:
        self.emit(
            {
                "type": "stage",
                "node": node,
                **STAGE_META[node],
                "status": "warning",
                "message": message,
            }
        )


def framework_node(state: WritingState, config: RunnableConfig) -> dict[str, Any]:
    ctx: StageEmitter = config["configurable"]["ctx"]
    started = ctx.start("framework", "正在识别文种、拆解写作目标…")
    framework = build_framework(
        topic=state["topic"],
        genre_key=state.get("genre", "auto"),
        tone=state.get("tone", ""),
        length=state.get("length", 1200),
        tenant_name=state.get("tenant_name", ""),
        client=LLMClient(),
    )
    if framework.get("degraded"):
        ctx.warn("framework", framework.get("note", "模型不可用，已使用本地框架。"))
    ctx.done(
        "framework",
        started=started,
        summary=f"识别为「{framework['genre_label']}」，拆出 {len(framework['sections'])} 个一级结构。",
        detail={
            "genre": framework["genre"],
            "genre_label": framework["genre_label"],
            "confidence": framework["confidence"],
            "title": framework["title"],
            "sections": [section["heading"] for section in framework["sections"]],
            "engine": framework.get("engine"),
        },
    )
    return {"framework": framework, "genre_resolved": framework["genre"]}


def materials_node(state: WritingState, config: RunnableConfig) -> dict[str, Any]:
    ctx: StageEmitter = config["configurable"]["ctx"]
    started = ctx.start("materials", "正在做关键词与向量混合检索，撰写初稿…")
    framework = state["framework"]
    gather = gather_materials(
        tenant_id=state["tenant_id"],
        framework=framework,
        topic=state["topic"],
        use_materials=state.get("use_materials", True),
    )
    composed = compose_draft(
        tenant_id=state["tenant_id"],
        topic=state["topic"],
        framework=framework,
        gather=gather,
        client=LLMClient(),
    )
    if composed.get("degraded"):
        ctx.warn("materials", composed.get("note", "模型成稿失败，已使用本地引擎。"))
    if gather.get("note"):
        ctx.warn("materials", gather["note"])
    ctx.done(
        "materials",
        started=started,
        summary=(
            f"检索到 {len(gather['materials'])} 条素材，完成 {char_count(composed['draft'])} 字初稿。"
            if gather["materials"]
            else f"未启用素材或未命中，完成 {char_count(composed['draft'])} 字初稿。"
        ),
        detail={
            "materials": len(gather["materials"]),
            "queries": gather["queries"][:6],
            "terms": gather["terms"][:12],
            "engine": composed.get("engine"),
            "char_count": char_count(composed["draft"]),
        },
    )
    return {
        "gather": gather,
        "draft": composed["draft"],
        "trace": [*state.get("trace", []), {"node": "materials", "note": composed.get("note", "")}],
    }


def validation_node(state: WritingState, config: RunnableConfig) -> dict[str, Any]:
    ctx: StageEmitter = config["configurable"]["ctx"]
    started = ctx.start("validation", "正在运行 Python 规则脚本与模型规则自测…")
    framework = state["framework"]
    validation = validate_draft(
        draft=state["draft"],
        genre_key=framework["genre"],
        target_length=framework.get("constraints", {}).get("word_count", framework["length"]),
        materials_count=len(state.get("gather", {}).get("materials", [])),
        use_materials=state.get("use_materials", True),
        client=LLMClient(),
    )
    passed = sum(1 for check in validation["checks"] if check["passed"])
    ctx.done(
        "validation",
        started=started,
        summary=(
            f"规则自测 {passed}/{len(validation['checks'])} 项通过，综合评分 {validation['score']} 分。"
        ),
        detail={
            "score": validation["score"],
            "passed": validation["passed"],
            "checks_passed": passed,
            "checks_total": len(validation["checks"]),
            "repaired": validation["repaired"],
            "judge_engine": validation["judge"]["engine"],
            "char_count": validation["metrics"]["char_count"],
        },
    )
    return {
        "validation": validation,
        "final_text": validation["final_text"],
    }


def build_graph():
    graph = StateGraph(WritingState)
    graph.add_node("framework", framework_node)
    graph.add_node("materials", materials_node)
    graph.add_node("validation", validation_node)
    graph.add_edge(START, "framework")
    graph.add_edge("framework", "materials")
    graph.add_edge("materials", "validation")
    graph.add_edge("validation", END)
    return graph.compile()


GRAPH = build_graph()


def run_graph(
    initial: WritingState,
    *,
    loop: asyncio.AbstractEventLoop,
    queue: asyncio.Queue[dict[str, Any] | None],
) -> dict[str, Any]:
    """Run the synchronous LangGraph in a worker thread and push SSE events.

    Kept synchronous so it can be executed with `asyncio.to_thread` and cancelled
    cleanly; every event is marshalled back onto the API event loop.
    """

    def emit(event: dict[str, Any]) -> None:
        loop.call_soon_threadsafe(queue.put_nowait, event)

    ctx = StageEmitter(emit=emit)
    try:
        result = GRAPH.invoke(
            initial,
            config={"configurable": {"ctx": ctx}, "recursion_limit": 20},
        )
        result["trace"] = list(ctx.trace)
        return result
    finally:
        loop.call_soon_threadsafe(queue.put_nowait, None)
