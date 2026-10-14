from __future__ import annotations

import re

from app.graph.builder import GRAPH, StageEmitter


def test_graph_runs_three_nodes_and_produces_grounded_draft():
    events = []
    ctx = StageEmitter(emit=events.append)
    state = {
        "tenant_id": "beichen",
        "tenant_name": "北辰区数字政务中心",
        "conversation_id": "test-conversation",
        "topic": "推进政务服务“一网通办”提质增效，2027年一季度前完成窗口整合与数据共享",
        "genre": "notice",
        "tone": "庄重规范",
        "length": 1200,
        "use_materials": True,
        "trace": [],
    }
    result = GRAPH.invoke(state, config={"configurable": {"ctx": ctx}})

    assert [stage["node"] for stage in ctx.trace] == ["framework", "materials", "validation"]
    assert result["framework"]["genre"] == "notice"
    assert len(result["framework"]["sections"]) >= 3
    assert len(result["gather"]["materials"]) >= 2
    assert result["validation"]["passed"] is True
    assert result["validation"]["score"] >= 72
    assert result["final_text"].startswith("关于")
    assert "特此通知" in result["final_text"]

    citations = [int(value) for value in re.findall(r"\[(\d+)\]", result["final_text"])]
    assert len(citations) >= 2
    assert max(citations) <= len(result["gather"]["materials"])
    assert len(result["validation"]["rule_checks"]) == len(result["validation"]["checks"])


def test_graph_can_disable_materials():
    ctx = StageEmitter(emit=lambda _: None)
    state = {
        "tenant_id": "beichen",
        "tenant_name": "北辰区数字政务中心",
        "conversation_id": "test-no-materials",
        "topic": "2026年度数字政府建设工作总结",
        "genre": "summary",
        "tone": "平实务实",
        "length": 1500,
        "use_materials": False,
        "trace": [],
    }
    result = GRAPH.invoke(state, config={"configurable": {"ctx": ctx}})
    assert result["gather"]["materials"] == []
    citation_check = next(
        check for check in result["validation"]["checks"] if check["id"] == "citation"
    )
    assert citation_check["passed"] is True
    assert "跳过" in citation_check["detail"]
