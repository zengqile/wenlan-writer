from __future__ import annotations

import json
from typing import Any

from ..db import fetch_all, fetch_one, json_load, new_id, transaction, utcnow
from ..text import chunk_text, extract_keywords
from . import rag


def list_documents(tenant_id: str, query: str = "") -> list[dict[str, Any]]:
    like = f"%{query.strip()}%"
    rows = fetch_all(
        """SELECT d.*, (SELECT COUNT(*) FROM chunks c WHERE c.document_id = d.id) AS chunk_count
           FROM documents d
           WHERE d.tenant_id = ? AND (? = '' OR d.title LIKE ? OR d.content LIKE ?)
           ORDER BY d.updated_at DESC""",
        (tenant_id, query.strip(), like, like),
    )
    return [
        {
            "id": row["id"],
            "title": row["title"],
            "genre": row["genre"],
            "tags": json_load(row["tags_json"], []),
            "content": row["content"],
            "is_seed": bool(row["is_seed"]),
            "chunk_count": row["chunk_count"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }
        for row in rows
    ]


def get_document(tenant_id: str, document_id: str) -> dict[str, Any] | None:
    row = fetch_one(
        "SELECT * FROM documents WHERE id = ? AND tenant_id = ?",
        (document_id, tenant_id),
    )
    if not row:
        return None
    return {
        "id": row["id"],
        "title": row["title"],
        "genre": row["genre"],
        "tags": json_load(row["tags_json"], []),
        "content": row["content"],
        "is_seed": bool(row["is_seed"]),
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def create_document(
    tenant_id: str,
    *,
    title: str,
    content: str,
    genre: str = "reference",
    tags: list[str] | None = None,
) -> dict[str, Any]:
    title = title.strip()
    content = content.strip()
    if not title:
        raise ValueError("文档标题不能为空")
    if len(content) < 20:
        raise ValueError("素材内容至少需要 20 个字")
    tags = [tag.strip() for tag in (tags or []) if tag.strip()][:8]
    if not tags:
        tags = extract_keywords(content, 4)
    now = utcnow()
    document_id = new_id("doc")
    with transaction() as conn:
        conn.execute(
            """INSERT INTO documents
               (id, tenant_id, title, genre, tags_json, content, is_seed, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, 0, ?, ?)""",
            (
                document_id,
                tenant_id,
                title,
                genre or "reference",
                json.dumps(tags, ensure_ascii=False),
                content,
                now,
                now,
            ),
        )
        chunks = chunk_text(content)
        rows = []
        for ordinal, chunk in enumerate(chunks):
            keywords = list(dict.fromkeys([*tags, *extract_keywords(chunk, 6)]))
            rows.append(
                (
                    new_id("chk"),
                    document_id,
                    tenant_id,
                    ordinal,
                    title,
                    chunk,
                    json.dumps(keywords, ensure_ascii=False),
                )
            )
        conn.executemany(
            """INSERT INTO chunks
               (id, document_id, tenant_id, ordinal, title, content, keywords_json)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            rows,
        )
    document = get_document(tenant_id, document_id)
    assert document is not None
    document["chunk_count"] = len(chunks)
    return document


def delete_document(tenant_id: str, document_id: str) -> bool:
    with transaction() as conn:
        cursor = conn.execute(
            "DELETE FROM documents WHERE id = ? AND tenant_id = ?",
            (document_id, tenant_id),
        )
        return cursor.rowcount > 0


def stats(tenant_id: str) -> dict[str, Any]:
    row = fetch_one(
        """SELECT
             (SELECT COUNT(*) FROM documents WHERE tenant_id = ?) AS documents,
             (SELECT COUNT(*) FROM chunks WHERE tenant_id = ?) AS chunks,
             (SELECT COUNT(*) FROM conversations WHERE tenant_id = ?) AS conversations,
             (SELECT COUNT(*) FROM runs WHERE tenant_id = ? AND status = 'succeeded') AS completed_runs""",
        (tenant_id, tenant_id, tenant_id, tenant_id),
    ) or {}
    return {
        "documents": row.get("documents", 0),
        "chunks": row.get("chunks", 0),
        "conversations": row.get("conversations", 0),
        "completed_runs": row.get("completed_runs", 0),
    }


def search(tenant_id: str, query: str, top_k: int = 6) -> dict[str, Any]:
    chunks, terms = rag.search(tenant_id, query, top_k=top_k)
    return {
        "query": query,
        "terms": terms,
        "results": [chunk.as_dict() for chunk in chunks],
    }
