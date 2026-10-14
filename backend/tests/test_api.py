from __future__ import annotations

import json


def test_meta_and_tenants(client):
    meta = client.get("/api/meta").json()
    assert meta["app"] == "文澜 WenLan"
    assert len(meta["genres"]) == 8
    assert meta["engine"]["mode"] == "offline"

    tenants = client.get("/api/tenants").json()["tenants"]
    assert {tenant["id"] for tenant in tenants} == {"beichen", "hangyuan", "yunlan"}


def test_documents_are_isolated_between_tenants(client):
    payload = {
        "title": "北辰区量子咖啡机采购说明",
        "content": "为改善值班环境，拟采购量子咖啡机两台，预算共计八千元，按政府采购程序办理。",
        "genre": "reference",
        "tags": ["咖啡机", "采购"],
    }
    created = client.post(
        "/api/documents", json=payload, headers={"X-Tenant-Id": "beichen"}
    )
    assert created.status_code == 201
    document_id = created.json()["document"]["id"]

    beichen = client.get("/api/documents", headers={"X-Tenant-Id": "beichen"}).json()
    assert any(document["id"] == document_id for document in beichen["documents"])

    hangyuan = client.get("/api/documents", headers={"X-Tenant-Id": "hangyuan"}).json()
    assert all(document["id"] != document_id for document in hangyuan["documents"])

    hidden = client.get(
        f"/api/documents/{document_id}", headers={"X-Tenant-Id": "hangyuan"}
    )
    assert hidden.status_code == 404


def test_conversation_isolation_and_streaming(client):
    response = client.post(
        "/api/chat/stream",
        json={
            "content": "推进政务服务“一网通办”提质增效，年底前完成窗口整合",
            "genre": "notice",
            "tone": "庄重规范",
            "length": 1000,
            "use_materials": True,
        },
        headers={"X-Tenant-Id": "beichen"},
    )
    assert response.status_code == 200
    body = response.text
    assert "event: meta" in body
    assert "event: stage" in body
    assert "event: final" in body
    assert "event: done" in body

    final_line = next(
        line for line in body.splitlines() if line.startswith("data:") and '"type": "final"' in line
    )
    final = json.loads(final_line[5:].strip())
    conversation_id = final["conversation"]["id"]
    assert final["validation"]["score"] >= 72
    assert final["message"]["role"] == "assistant"

    detail = client.get(
        f"/api/conversations/{conversation_id}", headers={"X-Tenant-Id": "beichen"}
    )
    assert detail.status_code == 200
    messages = detail.json()["conversation"]["messages"]
    assert [message["role"] for message in messages] == ["user", "assistant"]

    cross_tenant = client.get(
        f"/api/conversations/{conversation_id}", headers={"X-Tenant-Id": "hangyuan"}
    )
    assert cross_tenant.status_code == 404

    export = client.get(
        f"/api/runs/{final['run_id']}/export?format=md",
        headers={"X-Tenant-Id": "beichen"},
    )
    assert export.status_code == 200
    assert "校验摘要" in export.text
