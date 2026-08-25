from __future__ import annotations

import re
from collections import Counter
from typing import Iterable

CJK = r"\u4e00-\u9fff"
CJK_SEQUENCE = re.compile(f"[{CJK}]+")
LATIN = re.compile(r"[a-zA-Z][a-zA-Z0-9+#.\-]*")
SENTENCE_SPLIT = re.compile(r"(?<=[。！？；!?;])")
PARAGRAPH_SPLIT = re.compile(r"\n\s*\n|\n(?=[一二三四五六七八九十]+、)")

STOPWORDS = {
    "我们",
    "你们",
    "他们",
    "一个",
    "以及",
    "进行",
    "通过",
    "相关",
    "有关",
    "工作",
    "情况",
    "问题",
    "要求",
    "推进",
    "加强",
    "进一步",
    "已经",
    "可以",
    "需要",
    "这个",
    "那个",
    "为了",
    "根据",
    "关于",
    "对于",
    "其中",
    "同时",
    "目前",
    "主要",
    "重点",
    "全面",
    "持续",
    "不断",
    "切实",
    "有效",
    "充分",
    "认真",
    "积极",
    "统筹",
    "建立",
    "完善",
    "提升",
    "推动",
}

DOMAIN_TERMS = (
    "一网通办",
    "数字政府",
    "数字政务",
    "政务服务",
    "营商环境",
    "数据共享",
    "数据治理",
    "人工智能",
    "大模型",
    "智能体",
    "基层减负",
    "基层治理",
    "社区养老",
    "养老服务",
    "教育数字化",
    "教学改革",
    "课程建设",
    "师资培训",
    "专项资金",
    "智慧园区",
    "项目管理",
    "新闻发布",
    "舆情回应",
    "公文写作",
    "数据安全",
    "个人信息保护",
    "算力",
    "场景创新",
    "产业生态",
    "人才引育",
    "绩效评价",
    "督查考核",
    "部门协同",
    "流程再造",
    "窗口服务",
    "帮办代办",
    "跨省通办",
    "免申即享",
    "一件事",
    "接诉即办",
    "企业开办",
    "项目审批",
    "政务云",
    "信息化",
    "数字化改革",
    "高质量发展",
    "共同富裕",
    "风险防控",
    "应急管理",
)


def char_count(text: str) -> int:
    return len(re.sub(r"\s+", "", text or ""))


def cjk_bigrams(text: str) -> list[str]:
    grams: list[str] = []
    for sequence in CJK_SEQUENCE.findall(text or ""):
        if len(sequence) == 1:
            grams.append(sequence)
            continue
        grams.extend(sequence[i : i + 2] for i in range(len(sequence) - 1))
    return grams


def tokenize(text: str) -> list[str]:
    tokens = cjk_bigrams(text)
    tokens.extend(token.lower() for token in LATIN.findall(text or ""))
    return tokens


def extract_keywords(text: str, limit: int = 8) -> list[str]:
    normalized = text or ""
    found: list[str] = []
    for term in DOMAIN_TERMS:
        if term in normalized and term not in found:
            found.append(term)
    grams = [
        gram
        for gram, _ in Counter(cjk_bigrams(normalized)).most_common(80)
        if gram not in STOPWORDS and len(gram) == 2 and not gram.isdigit()
    ]
    for gram in grams:
        if len(found) >= limit:
            break
        if gram not in found:
            found.append(gram)
    return found[:limit]


def query_terms(text: str, limit: int = 12) -> list[str]:
    normalized = (text or "").lower()
    terms: list[str] = [term for term in DOMAIN_TERMS if term in normalized]
    grams = [
        gram
        for gram, count in Counter(cjk_bigrams(normalized)).most_common(60)
        if count >= 1 and gram not in STOPWORDS and len(gram) == 2
    ]
    for gram in grams:
        if len(terms) >= limit:
            break
        if gram not in terms:
            terms.append(gram)
    return terms[:limit]


def split_sentences(text: str) -> list[str]:
    parts = [part.strip() for part in SENTENCE_SPLIT.split(text or "") if part.strip()]
    return parts


def split_paragraphs(text: str) -> list[str]:
    return [part.strip() for part in PARAGRAPH_SPLIT.split((text or "").strip()) if part.strip()]


def chunk_text(text: str, max_chars: int = 420, overlap: int = 60) -> list[str]:
    paragraphs = split_paragraphs(text)
    chunks: list[str] = []
    buffer = ""
    for paragraph in paragraphs:
        if len(paragraph) > max_chars:
            if buffer:
                chunks.append(buffer.strip())
                buffer = ""
            sentences = split_sentences(paragraph)
            current = ""
            for sentence in sentences:
                if len(current) + len(sentence) > max_chars and current:
                    chunks.append(current.strip())
                    current = ""
                current += sentence
            if current.strip():
                buffer = current.strip()
            continue
        candidate = f"{buffer}\n{paragraph}".strip() if buffer else paragraph
        if len(candidate) > max_chars and buffer:
            chunks.append(buffer.strip())
            buffer = paragraph.strip()
        else:
            buffer = candidate
    if buffer.strip():
        chunks.append(buffer.strip())
    return chunks or ([text.strip()] if (text or "").strip() else [])


def clip(text: str, limit: int = 180) -> str:
    cleaned = re.sub(r"\s+", " ", text or "").strip()
    return cleaned if len(cleaned) <= limit else cleaned[: limit - 1] + "…"


def unique(values: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        if value and value not in seen:
            seen.add(value)
            result.append(value)
    return result
