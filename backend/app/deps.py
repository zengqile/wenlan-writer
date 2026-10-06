from __future__ import annotations

from typing import Any

from fastapi import Header, HTTPException

from .db import fetch_one


def require_tenant(x_tenant_id: str = Header(default="beichen", alias="X-Tenant-Id")) -> dict[str, Any]:
    tenant_id = (x_tenant_id or "beichen").strip()
    tenant = fetch_one("SELECT * FROM tenants WHERE id = ?", (tenant_id,))
    if not tenant:
        raise HTTPException(status_code=404, detail=f"未知的写作空间：{tenant_id}")
    return tenant
