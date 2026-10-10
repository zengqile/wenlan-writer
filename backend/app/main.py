"""FastAPI entrypoint for WenLan."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .api.routes import router
from .config import BASE_DIR, settings
from .db import init_db

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s · %(message)s")
logger = logging.getLogger("wenlan")

FRONTEND_DIST = BASE_DIR.parent / "frontend" / "dist"


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    logger.info("WenLan ready · engine=%s · db=%s", settings.engine_mode, settings.database_path)
    yield


app = FastAPI(
    title="文澜 WenLan API",
    description="多租户、可校验的中文文稿写作助手：LangGraph × FastAPI × React",
    version="0.9.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)


@app.get("/api", include_in_schema=False)
def api_root() -> dict[str, str]:
    return {"name": "文澜 WenLan", "docs": "/docs", "health": "/api/health"}


if (FRONTEND_DIST / "assets").exists():
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")


@app.get("/{full_path:path}", include_in_schema=False)
def spa(full_path: str):
    if full_path.startswith("api/"):
        raise HTTPException(status_code=404, detail="Not found")
    index = FRONTEND_DIST / "index.html"
    if index.exists():
        return FileResponse(index, headers={"Cache-Control": "no-cache"})
    return {
        "message": "前端尚未构建。开发模式请访问 Vite 服务（默认 http://localhost:5173）。",
        "api_docs": "/docs",
    }
