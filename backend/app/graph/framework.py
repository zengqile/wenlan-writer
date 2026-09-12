from __future__ import annotations

import json
from typing import Any

from ..genre import GenreSpec, detect_genre, get_genre, make_title
from ..services.llm import LLMClient, parse_json
from ..text import extract_keywords

FRAMEWORK_SYSTEM = """你是区县级党政机关和高校、企业共用的公文写作专家。
你的任务不是写全文，而是为给定题目设计一份可以直接执行的写作框架。

必须遵守：
1. 先判断文种，再按该文种的规范安排结构；文种不得混用。
2. 每个一级标题必须使用「一、二、三」中文序号，标题短而实，不写空话。
3. 每一节给出 2—4 个写作要点，要点要能指导撰稿人落笔，包含责任主体、动作、时限或数据口径。
4. 为每一节给出 1—2 条素材检索 query，用名词短语，不要整句。
5. 只输出 JSON，不要 Markdown 代码围栏，不要解释。"""


def _offline_framework(
    *,
    topic: str,
    genre: GenreSpec,
    tone: str,
    length: int,
    confidence: float,
    tenant_name: str,
) -> dict[str, Any]:
    sections = []
    for section in genre.sections:
        points = list(section.points)
        points[0] = points[0].replace("本次", f"“{topic[:26]}”")
        sections.append(
            {
                "key": section.key,
                "heading": section.heading,
                "purpose": section.purpose,
                "points": points,
                "queries": list(section.queries),
            }
        )
    must_include = [topic] if topic else []
    must_include.extend(extract_keywords(topic, 3))
    return {
        "genre": genre.key,
        "genre_label": genre.label,
        "confidence": confidence,
        "title": make_title(genre.key, topic),
        "audience": genre.audience,
        "tone": tone or genre.tone,
        "length": length or genre.default_length,
        "sections": sections,
        "constraints": {
            "word_count": length or genre.default_length,
            "min_citations": 2,
            "must_include": list(dict.fromkeys(must_include))[:5],
            "avoid": ["空话套话", "未经核实的数字", "与文种不符的结束语"],
        },
        "rationale": f"按「{genre.label}」规范组织，采用{len(sections)}段式结构，面向{genre.audience}。",
        "tenant": tenant_name,
        "engine": "offline",
        "degraded": False,
        "note": "",
    }


def _llm_messages(
    *,
    topic: str,
    genre: GenreSpec,
    tone: str,
    length: int,
    tenant_name: str,
) -> list[dict[str, str]]:
    skeleton = [
        {
            "key": section.key,
            "heading": section.heading,
            "purpose": section.purpose,
            "suggested_points": list(section.points),
        }
        for section in genre.sections
    ]
    user = f"""写作空间：{tenant_name}
题目：{topic}
指定文种：{genre.label}（{genre.description}）
语气：{tone or genre.tone}
目标篇幅：{length or genre.default_length} 字
建议骨架（可微调标题措辞，但必须保留 key 与顺序）：
{json.dumps(skeleton, ensure_ascii=False, indent=2)}

请输出如下 JSON：
{{
  "genre": "{genre.key}",
  "genre_label": "{genre.label}",
  "confidence": 0.0-1.0,
  "title": "符合文种规范的完整标题",
  "audience": "主送或受众",
  "tone": "语气",
  "sections": [
    {{"key": "对应 key", "heading": "一、……", "purpose": "本节目的", "points": ["要点1", "要点2"], "queries": ["检索词"]}}
  ],
  "constraints": {{"word_count": {length or genre.default_length}, "min_citations": 2, "must_include": ["必须出现的内容"], "avoid": ["要避免的问题"]}},
  "rationale": "一句话说明为什么这样搭框架"
}}"""
    return [
        {"role": "system", "content": FRAMEWORK_SYSTEM},
        {"role": "user", "content": user},
    ]


def _merge_llm_framework(
    base: dict[str, Any],
    raw: dict[str, Any],
    genre: GenreSpec,
) -> dict[str, Any]:
    merged = dict(base)
    if isinstance(raw.get("title"), str) and 4 <= len(raw["title"]) <= 60:
        merged["title"] = raw["title"].strip()
    if isinstance(raw.get("audience"), str) and raw["audience"].strip():
        merged["audience"] = raw["audience"].strip()[:60]
    if isinstance(raw.get("tone"), str) and raw["tone"].strip():
        merged["tone"] = raw["tone"].strip()[:40]
    if isinstance(raw.get("rationale"), str) and raw["rationale"].strip():
        merged["rationale"] = raw["rationale"].strip()[:200]
    try:
        confidence = float(raw.get("confidence", base["confidence"]))
        merged["confidence"] = round(min(0.99, max(0.5, confidence)), 2)
    except (TypeError, ValueError):
        pass

    incoming = {
        item.get("key"): item for item in raw.get("sections", []) if isinstance(item, dict)
    }
    sections: list[dict[str, Any]] = []
    for section in base["sections"]:
        patch = incoming.get(section["key"], {})
        heading = patch.get("heading")
        if not isinstance(heading, str) or not heading.strip():
            heading = section["heading"]
        points = patch.get("points")
        if not isinstance(points, list) or not points:
            points = section["points"]
        points = [str(point).strip()[:120] for point in points if str(point).strip()][:4]
        queries = patch.get("queries")
        if not isinstance(queries, list) or not queries:
            queries = section["queries"]
        queries = [str(query).strip()[:30] for query in queries if str(query).strip()][:3]
        sections.append(
            {
                "key": section["key"],
                "heading": heading.strip()[:36],
                "purpose": str(patch.get("purpose") or section["purpose"]).strip()[:120],
                "points": points,
                "queries": queries,
            }
        )
    merged["sections"] = sections
    constraints = raw.get("constraints")
    if isinstance(constraints, dict):
        merged["constraints"].update(
            {
                "must_include": [str(item)[:60] for item in constraints.get("must_include", [])][:6]
                or merged["constraints"]["must_include"],
                "avoid": [str(item)[:60] for item in constraints.get("avoid", [])][:6]
                or merged["constraints"]["avoid"],
            }
        )
    merged["engine"] = "model"
    return merged


def build_framework(
    *,
    topic: str,
    genre_key: str | None,
    tone: str,
    length: int,
    tenant_name: str,
    client: LLMClient | None = None,
) -> dict[str, Any]:
    topic = (topic or "").strip()
    if not topic:
        raise ValueError("写作主题不能为空")
    if len(topic) > 500:
        topic = topic[:500]

    confidence = 1.0
    if genre_key and genre_key != "auto":
        genre = get_genre(genre_key)
    else:
        detected, confidence = detect_genre(topic)
        genre = get_genre(detected)

    base = _offline_framework(
        topic=topic,
        genre=genre,
        tone=tone,
        length=length,
        confidence=confidence,
        tenant_name=tenant_name,
    )
    client = client or LLMClient()
    if not client.available:
        return base

    result = client.complete(
        _llm_messages(
            topic=topic,
            genre=genre,
            tone=tone,
            length=length,
            tenant_name=tenant_name,
        ),
        temperature=0.25,
        max_tokens=1800,
        json_mode=True,
    )
    if not result.text:
        base["degraded"] = result.degraded
        base["note"] = result.error or "模型不可用，已使用本地框架。"
        return base
    raw = parse_json(result.text)
    if not raw or not isinstance(raw.get("sections"), list):
        base["degraded"] = True
        base["note"] = "模型返回的框架格式不完整，已使用本地框架兜底。"
        return base
    merged = _merge_llm_framework(base, raw, genre)
    if merged["title"] == base["title"] and raw.get("title") == "":
        merged["title"] = base["title"]
    return merged
