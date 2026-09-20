from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from .genre import GenreSpec, get_genre
from .text import char_count

HEADING_RE = re.compile(r"^\s*([一二三四五六七八九十]+)、\s*(.+?)\s*$")
CITATION_RE = re.compile(r"\[(\d+)\]")
PLACEHOLDER_RE = re.compile(r"(待补充|待完善|待定|TODO|TBD|XXX|×××|【[^】]{0,20}】|此处填写|Lorem)", re.I)
COLLOQUIAL_RE = re.compile(r"(我觉得|咱们|超级|搞定|妥妥的|啦[。！]|emmm|yyds|😀|👍|干货满满)")
CN_NUM = "一二三四五六七八九十"


@dataclass(slots=True)
class RuleResult:
    id: str
    label: str
    description: str
    severity: str
    passed: bool
    detail: str
    excerpt: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "label": self.label,
            "description": self.description,
            "severity": self.severity,
            "passed": self.passed,
            "detail": self.detail,
            "excerpt": self.excerpt,
        }


def _headings(draft: str) -> list[tuple[str, str, int]]:
    result = []
    for index, line in enumerate(draft.splitlines()):
        match = HEADING_RE.match(line)
        if match:
            result.append((match.group(1), match.group(2), index))
    return result


def _first_line(draft: str) -> str:
    for line in draft.splitlines():
        if line.strip():
            return line.strip()
    return ""


def _excerpt(draft: str, term: str) -> str:
    position = draft.find(term)
    if position < 0:
        return ""
    return draft[max(0, position - 18) : position + 46].replace("\n", " ")


def run_rules(
    draft: str,
    *,
    genre_key: str,
    target_length: int,
    materials_count: int = 0,
    use_materials: bool = True,
) -> list[RuleResult]:
    genre: GenreSpec = get_genre(genre_key)
    draft = draft or ""
    headings = _headings(draft)
    heading_text = " ".join(heading for _, heading, _ in headings)
    title = _first_line(draft)
    length = char_count(draft)
    citations = [int(value) for value in CITATION_RE.findall(draft)]
    results: list[RuleResult] = []

    # 1. Title
    title_ok = False
    if genre.key == "press":
        title_ok = 4 <= len(title) <= 50 and "本报讯" not in title
    elif genre.key == "speech":
        title_ok = ("讲话" in title or "发言" in title or "致辞" in title) and len(title) <= 60
    elif genre.key == "summary":
        title_ok = ("总结" in title or "回顾" in title) and len(title) <= 60
    elif genre.key == "plan":
        title_ok = ("方案" in title or "计划" in title or "规划" in title) and len(title) <= 60
    elif genre.key == "report":
        title_ok = ("报告" in title) and len(title) <= 60
    elif genre.key == "request":
        title_ok = ("请示" in title) and len(title) <= 60
    elif genre.key == "research":
        title_ok = ("调研" in title or "调查" in title) and len(title) <= 60
    else:
        title_ok = ("通知" in title or title.startswith("关于")) and len(title) <= 60
    results.append(
        RuleResult(
            "title",
            "标题规范",
            "标题应包含文种或符合该文种的惯用命名方式。",
            "warning",
            title_ok,
            f"标题为「{title[:36]}」，符合{genre.label}命名要求。" if title_ok else f"标题「{title[:36]}」未体现{genre.label}文种特征。",
            "" if title_ok else title[:80],
        )
    )

    # 2. Length
    target = target_length or genre.default_length
    length_ok = target * 0.55 <= length <= target * 1.75
    results.append(
        RuleResult(
            "length",
            "篇幅达标",
            "成稿字数应处于目标篇幅的合理区间。",
            "warning",
            length_ok,
            f"正文 {length} 字，目标 {target} 字（合理区间 {int(target * 0.55)}—{int(target * 1.75)} 字）。"
            if length_ok
            else f"正文 {length} 字，偏离目标 {target} 字较多。",
        )
    )

    # 3. Placeholder
    placeholder = PLACEHOLDER_RE.search(draft)
    results.append(
        RuleResult(
            "placeholder",
            "无占位内容",
            "不得残留待补充、XX、TODO 等占位内容。",
            "error",
            placeholder is None,
            "未发现占位内容。" if placeholder is None else f"发现占位内容「{placeholder.group(0)}」。",
            _excerpt(draft, placeholder.group(0)) if placeholder else "",
        )
    )

    # 4. Tone
    colloquial = COLLOQUIAL_RE.search(draft)
    results.append(
        RuleResult(
            "tone",
            "语体正式",
            "不得使用口语化表达、表情符号或第一人称随意表述。",
            "error",
            colloquial is None,
            "语体总体正式。" if colloquial is None else f"发现口语化表达「{colloquial.group(0)}」。",
            _excerpt(draft, colloquial.group(0)) if colloquial else "",
        )
    )

    # 5. Citation
    if use_materials and materials_count > 0:
        invalid = [value for value in citations if value < 1 or value > materials_count]
        if not citations:
            citation_ok = False
            citation_detail = "正文没有任何 [n] 引用，无法回溯到检索素材。"
        elif invalid:
            citation_ok = False
            citation_detail = f"引用编号 {sorted(set(invalid))} 超出素材范围（共 {materials_count} 条）。"
        elif len(set(citations)) < 2:
            citation_ok = False
            citation_detail = f"仅引用了 {len(set(citations))} 条素材，建议至少引用 2 条。"
        else:
            citation_ok = True
            citation_detail = f"共 {len(citations)} 处引用，覆盖 {len(set(citations))} 条素材，编号均在范围内。"
    else:
        citation_ok = True
        citation_detail = "本次未启用素材检索，跳过引用溯源检查。"
    results.append(
        RuleResult(
            "citation",
            "素材可溯源",
            "引用素材时应使用 [n] 标注，且编号必须真实存在。",
            "error" if use_materials and materials_count else "warning",
            citation_ok,
            citation_detail,
        )
    )

    # 6. Numbering
    if genre.structure_mode == "paragraphs":
        numbering_ok = True
        numbering_detail = "新闻稿采用自然段结构，不要求一级序号。"
    elif not headings:
        numbering_ok = False
        numbering_detail = "未识别到「一、」层级标题。"
    else:
        expected = list(CN_NUM[: len(headings)])
        actual = [number for number, _, _ in headings]
        numbering_ok = actual == expected
        numbering_detail = (
            f"一级标题序号为 {'、'.join(actual)}，连续规范。"
            if numbering_ok
            else f"一级标题序号为 {'、'.join(actual)}，与预期的 {'、'.join(expected)} 不一致。"
        )
    results.append(
        RuleResult(
            "numbering",
            "层级序号连贯",
            "一级标题应使用「一、二、三」并保持连续。",
            "warning",
            numbering_ok,
            numbering_detail,
        )
    )

    # 7. Required sections
    missing: list[str] = []
    if genre.structure_mode == "headings":
        for section in genre.sections:
            aliases = section.aliases
            if not any(alias in heading_text for alias in aliases):
                missing.append(section.heading.split("、", 1)[-1])
    structure_ok = not missing
    results.append(
        RuleResult(
            "structure",
            "结构完整",
            f"应覆盖{genre.label}的关键结构："
            + "、".join(section.heading.split("、", 1)[-1] for section in genre.sections)
            + "。",
            "error",
            structure_ok,
            "关键结构均已覆盖。" if structure_ok else f"缺少结构：{'、'.join(missing)}。",
        )
    )

    # 8. Closing
    if genre.closing:
        needle = genre.closing.rstrip("。")
        closing_ok = needle in draft[-180:]
        results.append(
            RuleResult(
                "closing",
                "结束语匹配",
                f"{genre.label}应以「{genre.closing}」收束。",
                "error" if genre.key == "request" else "warning",
                closing_ok,
                "结束语使用正确。" if closing_ok else f"结尾未发现「{genre.closing}」。",
            )
        )

    # 9. Addressee for notice
    if genre.key == "notice":
        lines = [line.strip() for line in draft.splitlines() if line.strip()]
        addressee_ok = any(line.endswith(("：", ":")) and 4 <= len(line) <= 45 for line in lines[1:4])
        results.append(
            RuleResult(
                "addressee",
                "主送对象",
                "正文前应有明确的主送单位。",
                "warning",
                addressee_ok,
                "主送单位明确。" if addressee_ok else "标题下未识别到主送单位。",
            )
        )

    # 10. Request one-thing
    if genre.key == "request":
        one_thing_ok = draft.count("请示事项") <= 1 and "并请示" not in draft
        results.append(
            RuleResult(
                "one_thing",
                "一文一事",
                "一份请示只应聚焦一个请求事项。",
                "warning",
                one_thing_ok,
                "符合一文一事要求。" if one_thing_ok else "文中出现多个请示事项，建议拆分。",
            )
        )

    # 11. Genre-specific evidence keyword presence
    if genre.key == "notice":
        deadline_ok = bool(re.search(r"(\d{1,2}月|\d{4}年|前完成|年底前|月底前)", draft))
        results.append(
            RuleResult(
                "deadline",
                "时限明确",
                "部署类通知应给出清晰的时间节点。",
                "warning",
                deadline_ok,
                "已包含时间节点。" if deadline_ok else "未发现明确的时间节点。",
            )
        )

    return results


def score_rules(results: list[RuleResult]) -> int:
    score = 100
    for result in results:
        if result.passed:
            continue
        score -= 20 if result.severity == "error" else 7
    return max(0, score)


def summarize(results: list[RuleResult]) -> dict[str, Any]:
    failed = [result for result in results if not result.passed]
    errors = [result for result in failed if result.severity == "error"]
    warnings = [result for result in failed if result.severity != "error"]
    return {
        "score": score_rules(results),
        "passed": not errors and score_rules(results) >= 72,
        "error_count": len(errors),
        "warning_count": len(warnings),
        "summary": (
            "规则校验通过，未发现阻断性问题。"
            if not errors and not warnings
            else f"发现 {len(errors)} 个阻断问题、{len(warnings)} 个提醒项。"
        ),
    }


JUDGE_SYSTEM = """你是严格的公文规则评审员。你要逐条阅读规则，判断稿件是否满足，并给出可执行的修改意见。
不要评价文采，不要展开长篇分析；只依据给定的规则和稿件内容判断。
必须只输出 JSON，不要 Markdown 代码围栏。"""


def judge_messages(
    *,
    draft: str,
    genre: GenreSpec,
    target_length: int,
    rule_dicts: list[dict[str, Any]],
    materials: int,
) -> list[dict[str, str]]:
    rules_text = "\n".join(
        f"- {rule['id']} | {rule['label']} | {rule['description']} | 严重度:{rule['severity']}"
        for rule in rule_dicts
    )
    user = f"""文种：{genre.label}
目标篇幅：{target_length} 字
可用素材数：{materials}

规则清单：
{rules_text}

待评审稿件：
<<<
{draft[:7000]}
>>>

请输出：
{{
  "score": 0-100,
  "passed": true/false,
  "summary": "一句话结论",
  "rule_checks": [
    {{"rule_id": "规则id", "passed": true/false, "reason": "判断依据，不超过40字"}}
  ],
  "issues": [
    {{"rule_id": "规则id", "severity": "error/warning", "message": "具体问题", "excerpt": "稿件中的原文片段"}}
  ],
  "suggestions": ["最重要的修改建议，最多3条"]
}}
要求 rule_checks 覆盖全部规则，不得遗漏。"""
    return [{"role": "system", "content": JUDGE_SYSTEM}, {"role": "user", "content": user}]


def offline_rule_checks(results: list[RuleResult]) -> list[dict[str, Any]]:
    return [
        {
            "rule_id": result.id,
            "passed": result.passed,
            "reason": result.detail[:80],
        }
        for result in results
    ]


def merge_judgement(
    *,
    results: list[RuleResult],
    judgement: dict[str, Any] | None,
    model: str,
) -> dict[str, Any]:
    deterministic = summarize(results)
    judge_checks = []
    if judgement:
        raw_checks = judgement.get("rule_checks")
        if isinstance(raw_checks, list):
            judge_checks = [
                {
                    "rule_id": str(item.get("rule_id", "")),
                    "passed": bool(item.get("passed")),
                    "reason": str(item.get("reason", ""))[:120],
                }
                for item in raw_checks
                if isinstance(item, dict) and item.get("rule_id")
            ]
        try:
            judge_score = max(0, min(100, int(judgement.get("score", deterministic["score"]))))
        except (TypeError, ValueError):
            judge_score = deterministic["score"]
        judge_passed = bool(judgement.get("passed", judge_score >= 75))
        summary = str(judgement.get("summary", "")).strip()[:200]
        issues = judgement.get("issues") if isinstance(judgement.get("issues"), list) else []
        suggestions = judgement.get("suggestions") if isinstance(judgement.get("suggestions"), list) else []
        engine = "model"
    else:
        judge_score = deterministic["score"]
        judge_passed = deterministic["passed"]
        summary = deterministic["summary"]
        issues = []
        suggestions = []
        engine = "offline"

    final_score = round(deterministic["score"] * 0.68 + judge_score * 0.32)
    passed = deterministic["passed"] and judge_passed and final_score >= 72
    return {
        "score": final_score,
        "deterministic_score": deterministic["score"],
        "judge_score": judge_score,
        "passed": passed,
        "summary": summary or deterministic["summary"],
        "issues": issues,
        "suggestions": [str(item)[:160] for item in suggestions][:3],
        "rule_checks": judge_checks or offline_rule_checks(results),
        "judge": {
            "engine": engine,
            "model": model if engine == "model" else "rule-engine-v2",
            "score": judge_score,
            "passed": judge_passed,
        },
    }


def apply_safe_fixes(draft: str, genre_key: str) -> tuple[str, str]:
    genre = get_genre(genre_key)
    fixed = draft.strip()
    notes: list[str] = []
    if genre.closing and genre.closing.rstrip("。") not in fixed[-180:]:
        fixed = fixed.rstrip() + "\n\n" + genre.closing
        notes.append(f"补全「{genre.closing}」")
    fixed = re.sub(r"[ \t]+\n", "\n", fixed)
    fixed = re.sub(r"\n{3,}", "\n\n", fixed)
    return fixed, "；".join(notes)
