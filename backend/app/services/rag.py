from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from typing import Any, Iterable

from ..db import fetch_all, json_load
from ..text import clip, query_terms, tokenize


def _display_snippet(content: str, limit: int = 260) -> str:
    text = re.sub(r"(?:^|\n)\s*[^\n，。；]{2,32}[：:]\s*", " ", content or "")
    text = re.sub(r"([一二三四五六七八九十]+、)[^。]{2,26}。", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return clip(text, limit)


@dataclass(slots=True)
class RetrievedChunk:
    id: str
    document_id: str
    title: str
    content: str
    score: float
    bm25: float
    vector: float
    keywords: list[str]
    ordinal: int
    matched_terms: list[str]

    def as_dict(self, citation: int | None = None) -> dict[str, Any]:
        payload = {
            "id": self.id,
            "document_id": self.document_id,
            "title": self.title,
            "snippet": _display_snippet(self.content),
            "content": self.content,
            "score": round(self.score, 4),
            "bm25": round(self.bm25, 4),
            "vector": round(self.vector, 4),
            "keywords": self.keywords,
            "matched_terms": self.matched_terms,
            "ordinal": self.ordinal,
        }
        if citation is not None:
            payload["citation"] = citation
        return payload


def _bm25_scores(
    query_tokens: list[str],
    docs: list[list[str]],
    *,
    k1: float = 1.5,
    b: float = 0.75,
) -> list[float]:
    if not docs:
        return []
    n = len(docs)
    lengths = [max(1, len(doc)) for doc in docs]
    avg_len = sum(lengths) / n
    query_counts = Counter(query_tokens)
    scores = [0.0] * n
    for term, qtf in query_counts.items():
        df = sum(1 for doc in docs if term in doc)
        if df == 0:
            continue
        idf = math.log((n - df + 0.5) / (df + 0.5) + 1)
        for index, doc in enumerate(docs):
            tf = doc.count(term)
            if not tf:
                continue
            denom = tf + k1 * (1 - b + b * lengths[index] / avg_len)
            scores[index] += idf * (tf * (k1 + 1) / denom) * min(2.0, 0.6 + qtf * 0.4)
    return scores


def _tfidf_cosine(query_tokens: list[str], docs: list[list[str]]) -> list[float]:
    if not docs:
        return []
    df: Counter[str] = Counter()
    for doc in docs:
        df.update(set(doc))
    n = len(docs)
    idf = {term: math.log((1 + n) / (1 + count)) + 1 for term, count in df.items()}

    # Query terms absent from a document contribute zero to the dot product; the
    # denominator still uses each side's own norm, which is the standard cosine.
    query_counts = Counter(query_tokens)
    query_vec = {
        term: (1 + math.log(count)) * idf.get(term, math.log(1 + n) + 1)
        for term, count in query_counts.items()
        if count
    }
    q_norm = math.sqrt(sum(value * value for value in query_vec.values())) or 1.0
    result: list[float] = []
    for doc in docs:
        counts = Counter(doc)
        doc_vec = {
            term: (1 + math.log(count)) * idf.get(term, math.log(1 + n) + 1)
            for term, count in counts.items()
            if count
        }
        dot = sum(query_vec.get(term, 0.0) * value for term, value in doc_vec.items())
        norm = math.sqrt(sum(value * value for value in doc_vec.values())) or 1.0
        result.append(max(0.0, dot / (q_norm * norm)))
    return result


def _matched_terms(terms: Iterable[str], chunk: str, keywords: Iterable[str]) -> list[str]:
    haystack = chunk.lower()
    keyword_set = {keyword.lower() for keyword in keywords}
    matched: list[str] = []
    for term in terms:
        if term in haystack or term in keyword_set:
            matched.append(term)
    return list(dict.fromkeys(matched))


def search(
    tenant_id: str,
    queries: list[str] | str,
    *,
    top_k: int = 6,
    per_query: int = 2,
    min_score: float = 0.035,
) -> tuple[list[RetrievedChunk], list[str]]:
    query_list = [queries] if isinstance(queries, str) else list(queries)
    query_list = [query.strip() for query in query_list if query and query.strip()]
    if not query_list:
        return [], []

    rows = fetch_all(
        "SELECT id, document_id, title, content, keywords_json, ordinal FROM chunks WHERE tenant_id = ?",
        (tenant_id,),
    )
    if not rows:
        return [], []

    combined_query = " ".join(query_list)
    terms = query_terms(combined_query, 14)
    docs = [tokenize(f"{row['title']} {row['title']} {row['content']}") for row in rows]
    bm25 = _bm25_scores(tokenize(combined_query), docs)
    cosine = _tfidf_cosine(tokenize(combined_query), docs)
    max_bm25 = max(bm25) or 1.0

    candidates: dict[str, RetrievedChunk] = {}
    for index, row in enumerate(rows):
        keywords = json_load(row.get("keywords_json"), [])
        matched = _matched_terms(terms, row["content"] + row["title"], keywords)
        keyword_ratio = len(matched) / max(1, len(terms))
        score = 0.45 * (bm25[index] / max_bm25) + 0.4 * cosine[index] + 0.15 * keyword_ratio
        if score < min_score:
            continue
        candidates[row["id"]] = RetrievedChunk(
            id=row["id"],
            document_id=row["document_id"],
            title=row["title"],
            content=row["content"],
            score=score,
            bm25=bm25[index] / max_bm25,
            vector=cosine[index],
            keywords=keywords,
            ordinal=row["ordinal"],
            matched_terms=matched[:8],
        )

    # Per-query reranking keeps section-specific evidence from being drowned out by
    # a long combined query. Results are merged by chunk id and then globally ranked.
    for query in query_list:
        query_vec = tokenize(query)
        if not query_vec:
            continue
        local_bm25 = _bm25_scores(query_vec, docs)
        local_cos = _tfidf_cosine(query_vec, docs)
        local_max = max(local_bm25) or 1.0
        ranked = sorted(
            range(len(rows)),
            key=lambda i: 0.55 * local_bm25[i] / local_max + 0.45 * local_cos[i],
            reverse=True,
        )[:per_query]
        for index in ranked:
            row = rows[index]
            local = 0.55 * local_bm25[index] / local_max + 0.45 * local_cos[index]
            if local < min_score:
                continue
            existing = candidates.get(row["id"])
            if existing:
                existing.score = max(existing.score, local * 0.96)
                continue
            candidates[row["id"]] = RetrievedChunk(
                id=row["id"],
                document_id=row["document_id"],
                title=row["title"],
                content=row["content"],
                score=local * 0.96,
                bm25=local_bm25[index] / local_max,
                vector=local_cos[index],
                keywords=json_load(row.get("keywords_json"), []),
                ordinal=row["ordinal"],
                matched_terms=_matched_terms(query_terms(query, 8), row["content"] + row["title"], []),
            )

    ordered = sorted(candidates.values(), key=lambda item: item.score, reverse=True)[:top_k]
    return ordered, terms


def search_for_sections(
    tenant_id: str,
    topic: str,
    section_queries: Iterable[str],
    *,
    top_k: int = 7,
) -> tuple[list[RetrievedChunk], list[str]]:
    queries = [topic]
    queries.extend(query for query in section_queries if query)
    seen: set[str] = set()
    unique_queries = []
    for query in queries:
        normalized = re.sub(r"\s+", "", query)
        if normalized not in seen:
            seen.add(normalized)
            unique_queries.append(query)
    return search(tenant_id, unique_queries[:6], top_k=top_k, per_query=2)
