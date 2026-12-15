"""FastAPI + WebSocket server for J.A.R.V.I.S. / E.D.I.T.H. AI Voice & Automation Assistant."""

from __future__ import annotations

import platform
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from agent import agent
from config import ROOT_DIR, settings
from tools.registry import TOOL_DEFINITIONS
from tools.system_control import get_system_status
from tools.time_and_weather import reminder_manager
from tts import synthesize_speech

app = FastAPI(title="J.A.R.V.I.S. / E.D.I.T.H. Voice Agent", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ConnectionManager:
    """Tracks connected WebSocket HUD clients for live events and reminder alerts."""

    def __init__(self) -> None:
        self.active: set[WebSocket] = set()

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self.active.add(ws)

    def disconnect(self, ws: WebSocket) -> None:
        self.active.discard(ws)

    async def broadcast(self, payload: dict[str, Any]) -> None:
        dead: list[WebSocket] = []
        for ws in list(self.active):
            try:
                await ws.send_json(payload)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.active.discard(ws)


ws_manager = ConnectionManager()


async def _on_reminder_fired(reminder: dict[str, Any]) -> None:
    await ws_manager.broadcast({"type": "reminder_fired", "reminder": reminder})


reminder_manager.set_callback(_on_reminder_fired)


class ChatRequest(BaseModel):
    message: str = ""
    image_base64: str | None = None
    persona: str | None = None


class TTSRequest(BaseModel):
    text: str
    provider: str | None = None
    voice: str | None = None


@app.get("/api/health")
async def health() -> dict[str, Any]:
    return {
        "ok": True,
        "assistant_name": settings.assistant_name,
        "ai_provider": settings.resolve_ai_provider(),
        "tts_provider": settings.tts_provider,
        "elevenlabs_configured": bool(settings.elevenlabs_api_key),
        "wake_words": settings.wake_words,
        "os": platform.system(),
        "tools_count": len(TOOL_DEFINITIONS),
    }


@app.get("/api/telemetry")
async def telemetry() -> dict[str, Any]:
    status = get_system_status()
    status["active_reminders"] = reminder_manager.list_active()
    return status


@app.post("/api/chat")
async def chat_endpoint(req: ChatRequest) -> dict[str, Any]:
    return await agent.process(req.message, image_base64=req.image_base64, persona=req.persona)


@app.post("/api/clear")
async def clear_history() -> dict[str, Any]:
    agent.clear_history()
    return {"ok": True}


@app.get("/api/reminders")
async def get_reminders() -> dict[str, Any]:
    return {"ok": True, "reminders": reminder_manager.list_active()}


@app.delete("/api/reminders/{reminder_id}")
async def delete_reminder(reminder_id: str) -> dict[str, Any]:
    res = reminder_manager.cancel(reminder_id)
    if not res.get("ok"):
        raise HTTPException(status_code=404, detail=res.get("error", "Not found"))
    return res


@app.post("/api/tts")
async def tts_endpoint(req: TTSRequest) -> Response:
    try:
        audio_bytes, media_type = await synthesize_speech(
            req.text, provider=req.provider, voice=req.voice
        )
        return Response(content=audio_bytes, media_type=media_type)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket) -> None:
    await ws_manager.connect(ws)
    await ws.send_json(
        {
            "type": "connected",
            "assistant_name": settings.assistant_name,
            "ai_provider": settings.resolve_ai_provider(),
            "wake_words": settings.wake_words,
        }
    )
    try:
        while True:
            data = await ws.receive_json()
            msg_type = data.get("type", "chat")

            if msg_type == "clear":
                agent.clear_history()
                await ws.send_json({"type": "cleared"})
                continue

            if msg_type == "chat":
                text = str(data.get("message", ""))
                image_b64 = data.get("image_base64")
                persona = data.get("persona")

                await ws.send_json({"type": "state", "state": "thinking"})

                async def emit(event: dict[str, Any]) -> None:
                    await ws.send_json(event)

                result = await agent.process(
                    text,
                    image_base64=image_b64,
                    persona=persona,
                    on_event=emit,
                )
                await ws.send_json({"type": "response", **result})
    except WebSocketDisconnect:
        ws_manager.disconnect(ws)
    except Exception:
        ws_manager.disconnect(ws)


# Serve built frontend automatically when available (single-command launch!)
FRONTEND_DIST = ROOT_DIR / "frontend" / "dist"
if FRONTEND_DIST.exists():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str) -> FileResponse:
        candidate = FRONTEND_DIST / full_path
        if full_path and candidate.exists() and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(FRONTEND_DIST / "index.html")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host=settings.host, port=settings.port, reload=False)
