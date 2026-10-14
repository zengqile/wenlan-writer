#!/usr/bin/env python
"""CLI rule checker for WenLan drafts.

Usage:
    python scripts/validate_doc.py --file draft.md --genre notice --target 1100
    python scripts/validate_doc.py --text "……" --genre report --json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.rules import run_rules  # noqa: E402
from app.text import char_count  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="文澜文稿规则校验脚本")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--file", type=Path, help="待校验的文本文件")
    source.add_argument("--text", type=str, help="直接传入文稿正文")
    parser.add_argument("--genre", default="notice", help="文种 key，如 notice/report/plan")
    parser.add_argument("--target", type=int, default=1200, help="目标字数")
    parser.add_argument("--materials", type=int, default=0, help="可用素材数量，用于引用校验")
    parser.add_argument("--no-materials", action="store_true", help="跳过素材引用校验")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    args = parser.parse_args()

    if args.file:
        draft = args.file.read_text(encoding="utf-8")
    else:
        draft = args.text or ""

    results = run_rules(
        draft,
        genre_key=args.genre,
        target_length=args.target,
        materials_count=args.materials,
        use_materials=not args.no_materials,
    )
    failures = [result for result in results if not result.passed]
    payload = {
        "genre": args.genre,
        "char_count": char_count(draft),
        "passed": not any(result.severity == "error" for result in failures),
        "error_count": sum(1 for result in failures if result.severity == "error"),
        "warning_count": sum(1 for result in failures if result.severity != "error"),
        "checks": [result.as_dict() for result in results],
    }
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(f"文种: {args.genre} | 字数: {payload['char_count']} | 结论: {'通过' if payload['passed'] else '需修改'}")
        for result in results:
            marker = "✓" if result.passed else ("✗" if result.severity == "error" else "!")
            print(f"  {marker} {result.label:<8} {result.detail}")
    return 0 if payload["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
