"""FastAPI REST API and static web UI for MailSnitch."""

from __future__ import annotations

import logging
from pathlib import Path

from fastapi import FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, StreamingResponse

from storage import Message, Storage

logger = logging.getLogger(__name__)

_WEB_DIR = Path(__file__).parent / "web"


def create_app(store: Storage) -> FastAPI:
    app = FastAPI(title="MailSnitch", docs_url=None, redoc_url=None)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["GET", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type"],
    )

    # ── Web UI ──────────────────────────────────────────────────────────────

    @app.get("/", response_class=HTMLResponse)
    async def index() -> HTMLResponse:
        return HTMLResponse((_WEB_DIR / "index.html").read_text())

    @app.get("/assets/app.js")
    async def app_js() -> Response:
        return Response(
            content=(_WEB_DIR / "app.js").read_text(),
            media_type="application/javascript",
        )

    # ── API v2 ───────────────────────────────────────────────────────────────

    @app.get("/api/v2/messages")
    async def list_messages(start: int = 0, limit: int = 25) -> dict:
        items, total = store.list(start, limit)
        return {
            "total": total,
            "count": len(items),
            "start": start,
            "items": [m.to_dict() for m in items],
        }

    @app.delete("/api/v2/messages", status_code=200)
    async def delete_all_messages() -> Response:
        store.delete_all()
        return Response(status_code=200)

    @app.get("/api/v2/messages/{message_id}")
    async def get_message(message_id: str) -> dict:
        msg = store.get(message_id)
        if msg is None:
            raise HTTPException(status_code=404, detail="not found")
        return msg.to_dict()

    @app.delete("/api/v2/messages/{message_id}", status_code=200)
    async def delete_message(message_id: str) -> Response:
        if not store.delete(message_id):
            raise HTTPException(status_code=404, detail="not found")
        return Response(status_code=200)

    @app.get("/api/v2/search")
    async def search(
        kind: str = "containing",
        query: str = "",
        start: int = 0,
        limit: int = 25,
    ) -> dict:
        all_msgs, _ = store.list(0, store.count())
        q = query.lower()
        matched = [m for m in all_msgs if _match(m, kind, q)]
        total = len(matched)
        items = matched[start : start + limit]
        return {
            "total": total,
            "count": len(items),
            "start": start,
            "items": [m.to_dict() for m in items],
        }

    @app.get("/api/v2/events")
    async def sse() -> StreamingResponse:
        async def _stream():
            yield ": ping\n\n"

        return StreamingResponse(_stream(), media_type="text/event-stream")

    return app


def _match(msg: Message, kind: str, q: str) -> bool:
    if kind == "from":
        return bool(msg.from_path and q in msg.from_path.address().lower())
    if kind == "to":
        return any(q in t.address().lower() for t in msg.to)
    # "containing" — search body and subject
    body = msg.content.body.lower() if msg.content else ""
    subj = ""
    if msg.content and msg.content.headers.get("Subject"):
        subj = msg.content.headers["Subject"][0].lower()
    return q in body or q in subj
