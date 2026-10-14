from __future__ import annotations

from app.genre import detect_genre
from app.rules import run_rules
from app.services import rag


def test_genre_router_recognises_notice_and_request():
    assert detect_genre("推进一网通办提质增效，年底前完成窗口整合")[0] == "notice"
    assert detect_genre("申请智慧园区二期建设专项资金1200万元")[0] == "request"
    assert detect_genre("2026年度数字政府建设工作总结")[0] == "summary"


def test_rules_catch_placeholders_and_bad_tone():
    draft = """关于做好有关工作的通知

各单位：

一、发文缘由

我觉得这项工作要搞定，材料待补充，引用[X]。

特此通知。
"""
    results = run_rules(
        draft,
        genre_key="notice",
        target_length=1000,
        materials_count=3,
        use_materials=True,
    )
    failed = {result.id for result in results if not result.passed}
    assert "placeholder" in failed
    assert "tone" in failed
    assert "citation" in failed
    assert "structure" in failed


def test_hybrid_search_is_tenant_scoped():
    chunks, terms = rag.search("beichen", "一网通办 窗口整合 数据共享", top_k=5)
    assert chunks
    assert terms
    assert all(chunk.bm25 >= 0 for chunk in chunks)
    assert all(chunk.vector >= 0 for chunk in chunks)
    assert any("一网通办" in chunk.title for chunk in chunks)

    other_chunks, _ = rag.search("hangyuan", "一网通办 窗口整合 数据共享", top_k=5)
    assert all("北辰" not in chunk.title for chunk in other_chunks)
