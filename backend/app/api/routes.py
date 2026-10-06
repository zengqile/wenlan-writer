from __future__ import annotations

import asyncio
import json
import re
import time
from typing import Any, AsyncIterator
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import PlainTextResponse, StreamingResponse

from ..db import (
    conversation_brief,
    fetch_all,
    fetch_one,
    json_load,
    message_payload,
    new_id,
    transaction,
    utcnow,
)
from ..deps import require_tenant
from ..genre import GENRE_MAP, detect_genre, genre_payload
from ..graph.builder import run_graph
from ..schemas import ChatRequest, DocumentCreate, SearchRequest
from ..services import knowledge
from ..services.llm import engine_status
from ..text import clip

router = APIRouter(prefix="/api")

TONES = [
    {"value": "庄重规范", "label": "庄重规范", "hint": "适合正式行文"},
    {"value": "简洁有力", "label": "简洁有力", "hint": "少修饰，重动作"},
    {"value": "平实务实", "label": "平实务实", "hint": "贴近基层表达"},
    {"value": "专业克制", "label": "专业克制", "hint": "适合调研与方案"},
]
LENGTHS = [
    {"value": 800, "label": "约 800 字", "hint": "短通知 / 新闻稿"},
    {"value": 1200, "label": "约 1200 字", "hint": "常规通知 / 报告"},
    {"value": 1800, "label": "约 1800 字", "hint": "讲话 / 总结"},
    {"value": 2500, "label": "约 2500 字", "hint": "方案 / 调研"},
]


def _now() -> str:
    return utcnow()


def _sse(event: str, payload: dict[str, Any]) -> str:
    body = {"type": event, **payload}
    return f"event: {event}\ndata: {json.dumps(body, ensure_ascii=False)}\n\n"


def _get_conversation(tenant_id: str, conversation_id: str) -> dict[str, Any]:
    row = fetch_one(
        "SELECT * FROM conversations WHERE id = ? AND tenant_id = ?",
        (conversation_id, tenant_id),
    )
    if not row:
        raise HTTPException(status_code=404, detail="文稿不存在或不属于当前写作空间")
    return row


def _conversation_detail(row: dict[str, Any]) -> dict[str, Any]:
    messages = fetch_all(
        "SELECT * FROM messages WHERE conversation_id = ? AND tenant_id = ? ORDER BY created_at ASC",
        (row["id"], row["tenant_id"]),
    )
    return {
        **conversation_brief(row),
        "messages": [message_payload(message) for message in messages],
    }


def _default_title(content: str) -> str:
    cleaned = re.sub(r"\s+", " ", content).strip()
    cleaned = re.sub(r"^(帮我|请帮我|麻烦|写一份|写一篇|起草)", "", cleaned).strip()
    return clip(cleaned, 30)


@router.get("/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "service": "wenlan", "time": _now()}


@router.get("/meta")
def meta() -> dict[str, Any]:
    return {
        "app": "文澜 WenLan",
        "version": "0.9.0",
        "genres": genre_payload(),
        "tones": TONES,
        "lengths": LENGTHS,
        "engine": engine_status(),
        "pipeline": [
            {"key": "framework", "label": "搭框架", "hint": "识别文种 · 生成结构"},
            {"key": "materials", "label": "找素材", "hint": "混合检索 · 组织初稿"},
            {"key": "validation", "label": "做校验", "hint": "规则脚本 · 模型自测"},
        ],
    }


@router.get("/tenants")
def tenants() -> dict[str, Any]:
    rows = fetch_all("SELECT * FROM tenants ORDER BY created_at ASC")
    result = []
    for row in rows:
        stats = knowledge.stats(row["id"])
        result.append(
            {
                "id": row["id"],
                "name": row["name"],
                "short_name": row["short_name"],
                "description": row["description"],
                "accent": row["accent"],
                "stats": stats,
            }
        )
    return {"tenants": result}


@router.get("/overview")
def overview(tenant: dict[str, Any] = Depends(require_tenant)) -> dict[str, Any]:
    conversations = fetch_all(
        """SELECT c.*, (SELECT COUNT(*) FROM messages m WHERE m.conversation_id = c.id) AS message_count
           FROM conversations c WHERE c.tenant_id = ?
           ORDER BY c.updated_at DESC LIMIT 6""",
        (tenant["id"],),
    )
    documents = knowledge.list_documents(tenant["id"])[:4]
    return {
        "tenant": {
            "id": tenant["id"],
            "name": tenant["name"],
            "short_name": tenant["short_name"],
            "description": tenant["description"],
            "accent": tenant["accent"],
        },
        "stats": knowledge.stats(tenant["id"]),
        "conversations": [conversation_brief(row) for row in conversations],
        "documents": [
            {
                "id": doc["id"],
                "title": doc["title"],
                "genre": doc["genre"],
                "tags": doc["tags"],
                "chunk_count": doc["chunk_count"],
                "updated_at": doc["updated_at"],
            }
            for doc in documents
        ],
        "engine": engine_status(),
    }


@router.get("/conversations")
def list_conversations(
    limit: int = Query(default=50, ge=1, le=100),
    tenant: dict[str, Any] = Depends(require_tenant),
) -> dict[str, Any]:
    rows = fetch_all(
        """SELECT c.*, (SELECT COUNT(*) FROM messages m WHERE m.conversation_id = c.id) AS message_count
           FROM conversations c WHERE c.tenant_id = ?
           ORDER BY c.updated_at DESC LIMIT ?""",
        (tenant["id"], limit),
    )
    return {"conversations": [conversation_brief(row) for row in rows]}


@router.get("/conversations/{conversation_id}")
def get_conversation(
    conversation_id: str,
    tenant: dict[str, Any] = Depends(require_tenant),
) -> dict[str, Any]:
    row = _get_conversation(tenant["id"], conversation_id)
    return {"conversation": _conversation_detail(row)}


@router.delete("/conversations/{conversation_id}")
def delete_conversation(
    conversation_id: str,
    tenant: dict[str, Any] = Depends(require_tenant),
) -> dict[str, Any]:
    with transaction() as conn:
        cursor = conn.execute(
            "DELETE FROM conversations WHERE id = ? AND tenant_id = ?",
            (conversation_id, tenant["id"]),
        )
    if not cursor.rowcount:
        raise HTTPException(status_code=404, detail="文稿不存在")
    return {"ok": True}


@router.post("/chat/stream")
async def chat_stream(
    payload: ChatRequest,
    tenant: dict[str, Any] = Depends(require_tenant),
) -> StreamingResponse:
    if payload.genre not in {"auto", *GENRE_MAP.keys()}:
        raise HTTPException(status_code=422, detail=f"不支持的文种：{payload.genre}")

    content = payload.content.strip()
    if not content:
        raise HTTPException(status_code=422, detail="写作要求不能为空")

    conversation: dict[str, Any]
    if payload.conversation_id:
        conversation = _get_conversation(tenant["id"], payload.conversation_id)
    else:
        resolved_genre = (
            payload.genre if payload.genre != "auto" else detect_genre(content)[0]
        )
        conversation_id = new_id("conv")
        now = _now()
        with transaction() as conn:
            conn.execute(
                """INSERT INTO conversations
                   (id, tenant_id, title, genre, topic, status, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, 'writing', ?, ?)""",
                (
                    conversation_id,
                    tenant["id"],
                    _default_title(content),
                    resolved_genre,
                    content[:300],
                    now,
                    now,
                ),
            )
        conversation = _get_conversation(tenant["id"], conversation_id)

    now = _now()
    user_message_id = new_id("msg")
    run_id = new_id("run")
    with transaction() as conn:
        conn.execute(
            """INSERT INTO messages (id, conversation_id, tenant_id, role, content, meta_json, created_at)
               VALUES (?, ?, ?, 'user', ?, '{}', ?)""",
            (user_message_id, conversation["id"], tenant["id"], content, now),
        )
        conn.execute(
            """INSERT INTO runs
               (id, conversation_id, tenant_id, status, request_json, result_json, created_at)
               VALUES (?, ?, ?, 'running', ?, '{}', ?)""",
            (
                run_id,
                conversation["id"],
                tenant["id"],
                json.dumps(payload.model_dump(), ensure_ascii=False),
                now,
            ),
        )
        conn.execute(
            "UPDATE conversations SET status = 'writing', updated_at = ? WHERE id = ?",
            (now, conversation["id"]),
        )

    initial = {
        "tenant_id": tenant["id"],
        "tenant_name": tenant["name"],
        "conversation_id": conversation["id"],
        "topic": content,
        "genre": payload.genre,
        "tone": payload.tone,
        "length": payload.length,
        "use_materials": payload.use_materials,
        "trace": [],
    }
    user_message = {
        "id": user_message_id,
        "role": "user",
        "content": content,
        "meta": {},
        "created_at": now,
    }

    async def events() -> AsyncIterator[str]:
        loop = asyncio.get_running_loop()
        queue: asyncio.Queue[dict[str, Any] | None] = asyncio.Queue()
        started = time.perf_counter()
        task = asyncio.create_task(
            asyncio.to_thread(run_graph, initial, loop=loop, queue=queue)
        )
        yield _sse(
            "meta",
            {
                "run_id": run_id,
                "conversation_id": conversation["id"],
                "user_message": user_message,
                "tenant": {"id": tenant["id"], "name": tenant["name"]},
            },
        )
        try:
            while True:
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=15)
                except asyncio.TimeoutError:
                    yield ": ping\n\n"
                    continue
                if event is None:
                    break
                yield _sse(str(event.get("type", "message")), event)
            result = await task
        except Exception as exc:  # pragma: no cover - defensive path
            message = f"写作流程中断：{type(exc).__name__}: {exc}"
            with transaction() as conn:
                conn.execute(
                    "UPDATE runs SET status = 'failed', result_json = ?, finished_at = ? WHERE id = ?",
                    (json.dumps({"error": message}, ensure_ascii=False), _now(), run_id),
                )
                conn.execute(
                    "UPDATE conversations SET status = 'failed', updated_at = ? WHERE id = ?",
                    (utcnow(), conversation["id"]),
                )
            yield _sse("error", {"message": message, "run_id": run_id})
            yield _sse("done", {"run_id": run_id, "ok": False})
            return

        framework = result.get("framework", {})
        gather = result.get("gather", {})
        validation = result.get("validation", {})
        final_text = result.get("final_text") or result.get("draft") or ""
        trace = result.get("trace", [])
        title = framework.get("title") or conversation["title"]
        genre = framework.get("genre") or conversation["genre"]
        finished = _now()
        meta = {
            "run_id": run_id,
            "genre": genre,
            "genre_label": framework.get("genre_label"),
            "title": title,
            "framework": framework,
            "materials": gather.get("materials", []),
            "retrieval": {
                "queries": gather.get("queries", []),
                "terms": gather.get("terms", []),
                "engine": gather.get("engine"),
                "note": gather.get("note", ""),
            },
            "validation": validation,
            "trace": trace,
            "duration_ms": int((time.perf_counter() - started) * 1000),
        }
        assistant_id = new_id("msg")
        with transaction() as conn:
            conn.execute(
                """INSERT INTO messages (id, conversation_id, tenant_id, role, content, meta_json, created_at)
                   VALUES (?, ?, ?, 'assistant', ?, ?, ?)""",
                (
                    assistant_id,
                    conversation["id"],
                    tenant["id"],
                    final_text,
                    json.dumps(meta, ensure_ascii=False),
                    finished,
                ),
            )
            conn.execute(
                """UPDATE conversations
                   SET title = ?, genre = ?, topic = ?, status = 'ready', updated_at = ?
                   WHERE id = ? AND tenant_id = ?""",
                (title[:60], genre, content[:300], finished, conversation["id"], tenant["id"]),
            )
            conn.execute(
                """UPDATE runs SET status = 'succeeded', result_json = ?, finished_at = ?
                   WHERE id = ?""",
                (
                    json.dumps(
                        {
                            "framework": framework,
                            "materials": gather.get("materials", []),
                            "retrieval": meta["retrieval"],
                            "validation": validation,
                            "trace": trace,
                            "title": title,
                            "genre": genre,
                        },
                        ensure_ascii=False,
                    ),
                    finished,
                    run_id,
                ),
            )
        conversation_row = fetch_one(
            "SELECT * FROM conversations WHERE id = ? AND tenant_id = ?",
            (conversation["id"], tenant["id"]),
        )
        assistant_message = {
            "id": assistant_id,
            "role": "assistant",
            "content": final_text,
            "meta": meta,
            "created_at": finished,
        }
        yield _sse(
            "final",
            {
                "run_id": run_id,
                "conversation": conversation_brief(conversation_row) if conversation_row else conversation,
                "message": assistant_message,
                "validation": validation,
                "framework": framework,
                "materials": gather.get("materials", []),
                "trace": trace,
            },
        )
        yield _sse("done", {"run_id": run_id, "ok": True})

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/runs/{run_id}")
def get_run(run_id: str, tenant: dict[str, Any] = Depends(require_tenant)) -> dict[str, Any]:
    row = fetch_one(
        "SELECT * FROM runs WHERE id = ? AND tenant_id = ?",
        (run_id, tenant["id"]),
    )
    if not row:
        raise HTTPException(status_code=404, detail="运行记录不存在")
    return {
        "id": row["id"],
        "conversation_id": row["conversation_id"],
        "status": row["status"],
        "request": json_load(row["request_json"], {}),
        "result": json_load(row["result_json"], {}),
        "created_at": row["created_at"],
        "finished_at": row["finished_at"],
    }


@router.get("/runs/{run_id}/export")
def export_run(
    run_id: str,
    format: str = Query(default="md", pattern="^(md|txt)$"),
    tenant: dict[str, Any] = Depends(require_tenant),
) -> PlainTextResponse:
    row = fetch_one(
        "SELECT * FROM runs WHERE id = ? AND tenant_id = ?",
        (run_id, tenant["id"]),
    )
    if not row or row["status"] != "succeeded":
        raise HTTPException(status_code=404, detail="可导出的成稿不存在")
    result = json_load(row["result_json"], {})
    validation = result.get("validation", {})
    title = result.get("title", "文稿")
    text = validation.get("final_text") or ""
    if not text:
        raise HTTPException(status_code=404, detail="成稿内容为空")
    if format == "md":
        lines = [
            f"# {title}",
            "",
            f"> 文种：{result.get('genre', '')} ｜ 校验评分：{validation.get('score', '-')} ｜ "
            f"规则项：{sum(1 for check in validation.get('checks', []) if check.get('passed'))}/"
            f"{len(validation.get('checks', []))} 通过",
            "",
            text,
            "",
            "---",
            "",
            "## 校验摘要",
            "",
            f"- 结论：{validation.get('summary', '')}",
            f"- 字数：{validation.get('metrics', {}).get('char_count', '-')}",
            f"- 引用素材：{len(result.get('materials', []))} 条",
        ]
        content = "\n".join(lines)
        media_type = "text/markdown; charset=utf-8"
        suffix = "md"
    else:
        content = text
        media_type = "text/plain; charset=utf-8"
        suffix = "txt"
    safe_name = re.sub(r"[\\/:*?\"<>|\s]+", "_", title)[:40] or "wenlan"
    ascii_name = "wenlan-draft"
    return PlainTextResponse(
        content,
        media_type=media_type,
        headers={
            "Content-Disposition": (
                f"attachment; filename=\"{ascii_name}.{suffix}\"; "
                f"filename*=UTF-8''{quote(safe_name)}.{suffix}"
            )
        },
    )


@router.get("/documents")
def list_documents(
    q: str = "",
    tenant: dict[str, Any] = Depends(require_tenant),
) -> dict[str, Any]:
    return {
        "documents": knowledge.list_documents(tenant["id"], q),
        "stats": knowledge.stats(tenant["id"]),
    }


@router.get("/documents/{document_id}")
def get_document(
    document_id: str,
    tenant: dict[str, Any] = Depends(require_tenant),
) -> dict[str, Any]:
    document = knowledge.get_document(tenant["id"], document_id)
    if not document:
        raise HTTPException(status_code=404, detail="素材不存在")
    return {"document": document}


@router.post("/documents", status_code=201)
def create_document(
    payload: DocumentCreate,
    tenant: dict[str, Any] = Depends(require_tenant),
) -> dict[str, Any]:
    try:
        document = knowledge.create_document(
            tenant["id"],
            title=payload.title,
            content=payload.content,
            genre=payload.genre,
            tags=payload.tags,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"document": document}


@router.delete("/documents/{document_id}")
def delete_document(
    document_id: str,
    tenant: dict[str, Any] = Depends(require_tenant),
) -> dict[str, Any]:
    if not knowledge.delete_document(tenant["id"], document_id):
        raise HTTPException(status_code=404, detail="素材不存在")
    return {"ok": True}


@router.post("/search")
def search_documents(
    payload: SearchRequest,
    tenant: dict[str, Any] = Depends(require_tenant),
) -> dict[str, Any]:
    return knowledge.search(tenant["id"], payload.query, payload.top_k)


@router.get("/search")
def search_documents_get(
    q: str = Query(min_length=1, max_length=300),
    top_k: int = Query(default=6, ge=1, le=12),
    tenant: dict[str, Any] = Depends(require_tenant),
) -> dict[str, Any]:
    return knowledge.search(tenant["id"], q, top_k)
