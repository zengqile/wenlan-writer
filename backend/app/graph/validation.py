from __future__ import annotations

import json
from typing import Any

from ..genre import get_genre
from ..rules import (
    RuleResult,
    apply_safe_fixes,
    judge_messages,
    merge_judgement,
    run_rules,
)
from ..services.llm import LLMClient, parse_json
from ..text import char_count

REVISE_SYSTEM = """你是公文修订编辑。请根据规则校验结果修订稿件，要求：
1. 保留原有文种、标题和一级结构，不改变事实与数字。
2. 只修复列出的问题；引用编号只能使用已有素材编号。
3. 不添加无法从原稿或素材中核实的内容。
4. 输出完整正文纯文本，不要解释、不要 Markdown 代码块。"""


def _revision_messages(
    *, draft: str, results: list[RuleResult], genre_label: str, target_length: int
) -> list[dict[str, str]]:
    issues = [
        {
            "rule": result.label,
            "severity": result.severity,
            "detail": result.detail,
        }
        for result in results
        if not result.passed
    ]
    return [
        {"role": "system", "content": REVISE_SYSTEM},
        {
            "role": "user",
            "content": f"""文种：{genre_label}
目标篇幅：{target_length} 字
需要修复的问题：
{json.dumps(issues, ensure_ascii=False, indent=2)}

待修订稿件：
<<<
{draft}
>>>

请输出修订后的完整稿件。""",
        },
    ]


def validate_draft(
    *,
    draft: str,
    genre_key: str,
    target_length: int,
    materials_count: int,
    use_materials: bool,
    client: LLMClient | None = None,
) -> dict[str, Any]:
    genre = get_genre(genre_key)
    client = client or LLMClient()

    fixed, fix_note = apply_safe_fixes(draft, genre_key)
    results = run_rules(
        fixed,
        genre_key=genre_key,
        target_length=target_length,
        materials_count=materials_count,
        use_materials=use_materials,
    )
    repaired = bool(fix_note)
    repair_notes = [fix_note] if fix_note else []
    revision_note = ""

    has_errors = any(not item.passed and item.severity == "error" for item in results)
    if has_errors and client.available:
        original_score = sum(1 for item in results if item.passed)
        response = client.complete(
            _revision_messages(
                draft=fixed,
                results=results,
                genre_label=genre.label,
                target_length=target_length,
            ),
            temperature=0.2,
            max_tokens=4200,
        )
        revised = response.text.strip()
        if revised and len(revised) >= 300:
            candidate_fixed, candidate_note = apply_safe_fixes(revised, genre_key)
            candidate_results = run_rules(
                candidate_fixed,
                genre_key=genre_key,
                target_length=target_length,
                materials_count=materials_count,
                use_materials=use_materials,
            )
            candidate_passed = sum(1 for item in candidate_results if item.passed)
            candidate_errors = sum(
                1 for item in candidate_results if not item.passed and item.severity == "error"
            )
            original_errors = sum(
                1 for item in results if not item.passed and item.severity == "error"
            )
            if candidate_errors < original_errors or (
                candidate_errors == original_errors and candidate_passed > original_score
            ):
                fixed = candidate_fixed
                results = candidate_results
                repaired = True
                revision_note = "模型按校验意见修订 1 次"
                if candidate_note:
                    repair_notes.append(candidate_note)

    judgement = None
    judge_error = ""
    if client.available:
        response = client.complete(
            judge_messages(
                draft=fixed,
                genre=genre,
                target_length=target_length,
                rule_dicts=[item.as_dict() for item in results],
                materials=materials_count,
            ),
            temperature=0.0,
            max_tokens=1800,
            json_mode=True,
        )
        if response.text:
            judgement = parse_json(response.text)
            if judgement is None:
                judge_error = "模型评审结果无法解析为 JSON，已采用本地规则评分。"
        else:
            judge_error = response.error or "模型评审不可用，已采用本地规则评分。"

    merged = merge_judgement(
        results=results,
        judgement=judgement,
        model=client.model,
    )
    merged.update(
        {
            "checks": [item.as_dict() for item in results],
            "metrics": {
                "char_count": char_count(fixed),
                "headings": sum(1 for line in fixed.splitlines() if line[:2] in {f"{n}、" for n in "一二三四五六七八九十"}),
                "citations": sum(1 for line in fixed.splitlines() if "[" in line),
                "materials": materials_count,
                "target_length": target_length,
            },
            "final_text": fixed,
            "repaired": repaired,
            "repair_note": "；".join(note for note in [*repair_notes, revision_note] if note),
            "judge_error": judge_error,
            "engine": "model" if client.available and judgement else "offline",
        }
    )
    return merged
