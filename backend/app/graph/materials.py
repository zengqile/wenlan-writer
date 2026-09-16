from __future__ import annotations

import json
import re
from typing import Any

from ..genre import get_genre
from ..services import rag
from ..services.llm import LLMClient
from ..text import clip, extract_keywords, split_sentences, unique

LEADS: dict[str, dict[str, str]] = {
    "notice": {
        "basis": "为深入贯彻落实区委、区政府关于数字政府建设的部署要求，进一步提升企业群众办事体验，现就{topic}有关事项通知如下。",
        "tasks": "要坚持问题导向，聚焦企业群众反映突出的堵点难点，重点抓好以下工作。",
        "requirements": "各部门要把此项工作摆在突出位置，压实责任、狠抓落实，确保各项任务按期完成。",
    },
    "report": {
        "progress": "今年以来，按照区委、区政府部署要求，各项重点工作有力有序推进。",
        "results": "从运行情况看，改革红利持续释放，企业群众获得感明显增强。",
        "problems": "对照高质量发展要求，工作中仍存在一些短板和薄弱环节。",
        "next": "下一步，将坚持目标导向和问题导向，重点抓好以下工作。",
    },
    "speech": {
        "situation": "当前，数字政务改革正处在爬坡过坎的关键阶段，机遇与挑战并存。",
        "focus": "做好下一阶段工作，重点要打好三场硬仗。",
        "guarantee": "任务已经明确，关键在于落实。",
    },
    "summary": {
        "overview": "2026年，我们坚持以企业群众获得感为标尺，统筹推进数字政府建设，各项工作取得新进展。",
        "work": "一年来，重点抓了以下几个方面。",
        "highlights": "在推进过程中，我们注重边实践、边总结，形成了一些可复制的做法。",
        "gaps": "在肯定成绩的同时，也清醒看到工作中的不足。",
        "plan": "下一步，将聚焦短板弱项，重点做好以下工作。",
    },
    "plan": {
        "goals": "坚持问题导向、目标导向、效果导向，力争通过三年努力，形成可复制、可推广的建设模式。",
        "tasks": "围绕总体目标，重点实施以下任务。",
        "steps": "按照“试点先行、逐步推开”的思路，分阶段组织实施。",
        "guarantee": "为确保方案落地见效，建立以下保障机制。",
    },
    "request": {
        "reason": "现将有关情况请示如下。",
        "basis": "本项目符合有关规划和资金管理规定，具备实施条件。",
        "items": "综合建设需求和资金测算，现提出如下请示事项。",
    },
    "research": {
        "background": "为摸清实际情况、找准问题症结，我们组织开展了专题调研。",
        "status": "从调研情况看，相关工作已具备一定基础。",
        "problems": "调研中，基层和群众反映比较集中的问题主要有以下几个方面。",
        "suggestions": "针对上述问题，提出以下建议。",
    },
    "press": {
        "lead": "",
        "body": "据了解，",
        "context": "下一步，",
    },
}

ACTION_SKIP = (
    "说明",
    "引用",
    "交代",
    "点明",
    "选取",
    "区分",
    "列出",
    "补充",
    "给出",
    "回答",
    "讲清",
    "把工作",
    "每件",
    "每个",
    "用一组",
    "用时间线",
    "用「",
    "用案例",
    "问题",
    "目标",
    "任务",
    "责任可",
)
ACTION_PREFIXES = (
    "明确",
    "建立",
    "完善",
    "推动",
    "加强",
    "开展",
    "建设",
    "梳理",
    "制定",
    "压减",
    "规范",
    "提升",
    "选取",
    "组建",
    "实行",
    "落实",
    "优化",
    "强化",
    "健全",
    "推进",
    "打造",
    "形成",
    "扩大",
    "清理",
    "整合",
    "编制",
    "培育",
    "举办",
    "出台",
    "打通",
    "深化",
    "坚持",
    "聚焦",
    "围绕",
    "抓好",
    "压实",
    "细化",
    "量化",
    "提出",
    "指出",
    "实施",
    "探索",
    "构建",
    "推行",
    "支持",
    "鼓励",
    "公布",
    "完成",
    "实现",
    "确保",
)


def _clean_title_for_reference(title: str) -> str:
    return re.sub(r"[《》]", "", title).strip()


def _clean_sentence(text: str) -> str:
    cleaned = text.strip()
    cleaned = re.sub(r"^[一二三四五六七八九十]+、[^。]{2,26}。", "", cleaned)
    cleaned = re.sub(r"^(本报讯|据了解|据悉|记者[^，。]{0,12}获悉)[，,\s]*", "", cleaned)
    cleaned = re.sub(r"^[^，。；]{2,26}[：:]\s*", "", cleaned)
    cleaned = cleaned.lstrip("，。；、 ")
    if cleaned and cleaned[-1] not in "。！？；":
        cleaned += "。"
    return cleaned


def _pick_sentences(content: str, terms: list[str], limit: int = 2) -> str:
    sentences = []
    for raw in split_sentences(content):
        cleaned = _clean_sentence(raw)
        if len(cleaned) < 20 or cleaned.endswith(("：", ":")):
            continue
        if cleaned[0] in "，。；、":
            continue
        sentences.append(cleaned)
    if not sentences:
        return ""
    scored = []
    for index, sentence in enumerate(sentences):
        score = sum(1 for term in terms if term and term in sentence)
        scored.append((score, index, sentence))
    scored.sort(key=lambda item: (-item[0], item[1]))
    best_score = scored[0][0] if scored else 0
    eligible = [item for item in scored if item[0] > 0] if best_score > 0 else scored
    chosen = sorted(eligible[:limit], key=lambda item: item[1])
    parts: list[str] = []
    total = 0
    for _, _, sentence in chosen:
        if parts and total + len(sentence) > 250:
            break
        parts.append(sentence)
        total += len(sentence)
    return "".join(parts)


def _action_sentence(points: list[str], limit: int = 3) -> str:
    actions = []
    for point in points:
        text = str(point).strip().rstrip("。")
        if not text or text.startswith(ACTION_SKIP):
            continue
        if not text.startswith(ACTION_PREFIXES):
            continue
        if len(text) > 42:
            text = text[:41] + "…"
        actions.append(text)
        if len(actions) >= limit:
            break
    if not actions:
        return ""
    if len(actions) == 1:
        return f"要{actions[0]}。"
    return "要" + "，".join(actions[:-1]) + f"，{actions[-1]}。"


def gather_materials(
    *,
    tenant_id: str,
    framework: dict[str, Any],
    topic: str,
    use_materials: bool = True,
) -> dict[str, Any]:
    if not use_materials:
        return {
            "materials": [],
            "queries": [],
            "terms": [],
            "engine": "disabled",
            "note": "本次写作关闭了素材检索，校验将跳过引用覆盖率检查。",
        }
    materials: list[dict[str, Any]] = []
    seen: set[str] = set()
    queries: list[str] = []
    all_terms: list[str] = []

    for section in framework.get("sections", []):
        section_queries = [*section.get("queries", [])[:2], topic]
        queries.extend(section_queries)
        chunks, terms = rag.search(
            tenant_id,
            section_queries,
            top_k=4,
            per_query=2,
        )
        all_terms.extend(terms)
        added = 0
        for chunk in chunks:
            if chunk.id in seen:
                continue
            payload = chunk.as_dict(citation=len(materials) + 1)
            payload["section_key"] = section["key"]
            payload["used"] = False
            materials.append(payload)
            seen.add(chunk.id)
            added += 1
            if added >= 3:
                break

    if len(materials) < 4:
        chunks, terms = rag.search(tenant_id, topic, top_k=4)
        all_terms.extend(terms)
        for chunk in chunks:
            if chunk.id in seen:
                continue
            payload = chunk.as_dict(citation=len(materials) + 1)
            payload["section_key"] = framework.get("sections", [{}])[0].get("key", "")
            payload["used"] = False
            materials.append(payload)
            seen.add(chunk.id)

    return {
        "materials": materials[:12],
        "queries": unique(queries)[:10],
        "terms": unique(all_terms)[:14],
        "engine": "hybrid-bm25-tfidf",
        "note": "" if materials else "素材库中未检索到高相关片段，成稿将主要依据框架生成。",
    }


def _offline_draft(
    *,
    topic: str,
    framework: dict[str, Any],
    materials: list[dict[str, Any]],
) -> str:
    genre = get_genre(framework.get("genre"))
    lines: list[str] = [framework.get("title") or topic]
    addressee = {
        "notice": "各街道办事处、区政府各委办局、各有关单位：",
        "report": "区政府：",
        "request": "区人民政府：",
        "speech": "同志们：",
    }.get(genre.key)
    if addressee:
        lines.extend(["", addressee])
    elif genre.key == "press":
        lines.append("")

    by_section: dict[str, list[dict[str, Any]]] = {}
    for material in materials:
        by_section.setdefault(material.get("section_key", ""), []).append(material)
    unused = list(materials)

    for index, section in enumerate(framework.get("sections", [])):
        key = section.get("key", "")
        heading = section.get("heading", "")
        if genre.structure_mode == "headings":
            lines.extend(["", heading])
        evidence_pool = by_section.get(key, []) or unused[:3]
        selected = evidence_pool[:3]
        for material in selected:
            if material in unused:
                unused.remove(material)

        lead_key = key if genre.key != "press" else ("body" if index == 1 else "lead" if index == 0 else "context")
        lead = LEADS.get(genre.key, {}).get(lead_key, "")
        if genre.key == "press":
            if index == 0:
                lead = "本报讯 近日，"
            elif index == 1:
                lead = "据了解，"
            else:
                lead = "下一步，"
        elif index == 0 and not lead:
            lead = f"现就{topic}有关工作作出如下安排。"
        if lead:
            lead = lead.format(topic=topic) if "{topic}" in lead else lead
            lines.append(lead if not lines or lines[-1] == "" else "\n" + lead)

        evidence_terms = unique([*section.get("queries", []), *extract_keywords(topic, 4)])
        used_sentences: set[str] = set()
        for material in selected:
            snippet = _pick_sentences(material["content"], evidence_terms)
            if snippet and snippet not in used_sentences:
                used_sentences.add(snippet)
                source = _clean_title_for_reference(material["title"])
                lines.append(f"根据《{source}》，{snippet}[{material['citation']}]")

        action = _action_sentence(section.get("points", []))
        if action:
            lines.append(action)

    # Fill a little more evidence if the draft is still thin.
    used_citations = {material["citation"] for material in materials if f"[{material['citation']}]" in "\n".join(lines)}
    for material in materials:
        if material["citation"] in used_citations or len("\n".join(lines)) > 1250:
            continue
        lines.extend(
            [
                "",
                f"此外，{clip(material['content'], 150)}[{material['citation']}]",
            ]
        )

    closing = genre.closing
    if closing:
        lines.extend(["", closing])
    text = "\n".join(lines)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return text


DRAFT_SYSTEM = """你是中文公文写作专家，擅长把写作框架和真实素材组织成可直接修改的公文初稿。
必须遵守：
1. 严格遵守给定文种的风格、结构与结束语，不得混用文种。
2. 只能使用提供的素材中的事实和数据；素材没有的内容不要编造，不要虚构人名、地点、金额、时间。
3. 引用素材时在句末标注 [n]，n 必须是素材编号；不要出现“素材1”“根据资料”等字样。
4. 输出纯文本：第一行是标题，之后是正文；不要用 Markdown 的 #、**、表格或代码块。
5. 一级标题使用「一、二、三」，二级标题使用「（一）（二）」，段落之间空一行。
6. 篇幅接近目标字数，语言准确、简明、庄重；不要写“以下是初稿”之类的说明。"""


def _llm_draft(
    *,
    topic: str,
    framework: dict[str, Any],
    materials: list[dict[str, Any]],
    client: LLMClient,
) -> tuple[str, bool, str]:
    material_payload = [
        {
            "citation": material["citation"],
            "title": material["title"],
            "content": material["content"],
        }
        for material in materials
    ]
    user = f"""写作题目：{topic}
目标篇幅：{framework.get('constraints', {}).get('word_count', framework.get('length', 1200))} 字
受众：{framework.get('audience')}
语气：{framework.get('tone')}
文种：{framework.get('genre_label')}
标题建议：{framework.get('title')}

框架：
{json.dumps(framework.get('sections', []), ensure_ascii=False, indent=2)}

可用素材（只能使用这些事实）：
{json.dumps(material_payload, ensure_ascii=False, indent=2) if material_payload else "无。请依据框架和公共常识写作，不要编造具体数字。"}

请直接输出完整初稿。"""
    result = client.complete(
        [{"role": "system", "content": DRAFT_SYSTEM}, {"role": "user", "content": user}],
        temperature=0.42,
        max_tokens=4200,
    )
    if not result.text:
        return "", result.degraded, result.error or "模型不可用"
    text = result.text.strip()
    text = re.sub(r"^```(?:text|markdown)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    text = text.replace("**", "").replace("###", "")
    title = framework.get("title", "")
    if title and title not in text[:120]:
        text = f"{title}\n\n{text}"
    if len(text) < 300:
        return "", True, "模型返回的正文过短"
    return text.strip(), False, ""


def compose_draft(
    *,
    tenant_id: str,
    topic: str,
    framework: dict[str, Any],
    gather: dict[str, Any],
    client: LLMClient | None = None,
) -> dict[str, Any]:
    materials = gather.get("materials", [])
    client = client or LLMClient()
    if client.available:
        text, degraded, note = _llm_draft(
            topic=topic,
            framework=framework,
            materials=materials,
            client=client,
        )
        if text:
            return {
                "draft": text,
                "engine": "model",
                "degraded": False,
                "note": "",
            }
        offline = _offline_draft(topic=topic, framework=framework, materials=materials)
        return {
            "draft": offline,
            "engine": "offline",
            "degraded": True,
            "note": note or "模型成稿失败，已切换到本地写作引擎。",
        }
    return {
        "draft": _offline_draft(topic=topic, framework=framework, materials=materials),
        "engine": "offline",
        "degraded": False,
        "note": "",
    }
