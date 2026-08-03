"""Anthos Intelligence Platform — FastAPI backend."""
import os
import uuid
import logging
import tempfile
from typing import AsyncGenerator

from fastapi import FastAPI, UploadFile, File, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.models import ChatRequest
from app.registry import registry
from app.memory import ModelMemory
from app.security import (
    SecurityHeadersMiddleware, limiter,
    validate_model_id, validate_conversation_id,
    new_conversation_id, safe_model_db_path,
    sanitize_error, MAX_UPLOAD_BYTES
)
from app.tools.file_parser import validate_and_parse
from app.utils.streaming import format_sse

# Agents
from agents.amy import AmyAgent
from agents.anthos import AnthosAgent
from agents.nia import NiaAgent

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Anthos Intelligence Platform", docs_url=None, redoc_url=None)

# Rate limiter
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# Security headers
app.add_middleware(SecurityHeadersMiddleware)

# CORS — local only
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000",
                   "http://localhost:8000", "http://127.0.0.1:8000"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Content-Type", "Accept"],
)

# Register models
registry.register("amy", AmyAgent, {
    "name": "Amy",
    "description": "Perceptive AI companion with memory, mood, and web access",
    "avatar": "amy",
    "tools": ["web_search", "vision"],
})
registry.register("anthos", AnthosAgent, {
    "name": "Anthos",
    "description": "Technical architect — Think in Streams",
    "avatar": "anthos",
    "tools": ["web_search"],
})
registry.register("nia", NiaAgent, {
    "name": "Nia",
    "description": "Knowledge and crisis navigation for underserved communities",
    "avatar": "nia",
    "tools": ["web_search"],
})

# Serve frontend
_frontend = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "frontend"))
if os.path.isdir(_frontend):
    app.mount("/", StaticFiles(directory=_frontend, html=True), name="frontend")


# ── Health ──────────────────────────────────────────────────────────────────

@app.get("/api/health")
async def health():
    return {"status": "ok", "models": [m["id"] for m in registry.list_all()]}


# ── Models ───────────────────────────────────────────────────────────────────

@app.get("/api/models")
async def list_models():
    return registry.list_all()


# ── Chat ─────────────────────────────────────────────────────────────────────

@app.post("/api/chat")
@limiter.limit("30/minute")
async def chat(request: Request, body: ChatRequest):
    validate_conversation_id(body.conversation_id)
    agent = registry.get(body.model.value)
    conv_id = body.conversation_id or new_conversation_id()
    mem = ModelMemory(safe_model_db_path(body.model.value))

    # Load history + append new user message
    history = mem.get_conversation(conv_id) if body.conversation_id else []
    messages = history + [m.model_dump() for m in body.messages]

    async def stream() -> AsyncGenerator[bytes, None]:
        full = ""
        rid = f"chatcmpl-{uuid.uuid4().hex[:8]}"
        try:
            async for token in agent.generate(
                messages=messages,
                tools=body.tools,
            ):
                full += token
                yield format_sse({
                    "id": rid,
                    "conv_id": conv_id,
                    "choices": [{"delta": {"content": token}}]
                }).encode()
        except Exception as exc:
            yield format_sse({"error": sanitize_error(exc)}).encode()
            return

        # Persist
        saved = messages + [{"role": "assistant", "content": full}]
        mem.save_conversation(conv_id, saved)
        yield format_sse("[DONE]").encode()

    return StreamingResponse(stream(), media_type="text/event-stream")


# ── File upload ───────────────────────────────────────────────────────────────

@app.post("/api/upload")
@limiter.limit("10/minute")
async def upload(request: Request, file: UploadFile = File(...)):
    raw = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(raw) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="File too large (max 10 MB).")

    suffix = os.path.splitext(file.filename or "")[1]
    # Don't trust the filename extension — validate_and_parse checks magic bytes
    with tempfile.NamedTemporaryFile(delete=False, suffix=".upload") as tmp:
        tmp.write(raw)
        tmp_path = tmp.name

    try:
        content = validate_and_parse(tmp_path, file.filename or "", raw)
    finally:
        os.unlink(tmp_path)

    return {"filename": file.filename, "content": content, "size": len(raw)}


# ── Conversations ─────────────────────────────────────────────────────────────

@app.get("/api/conversations/{model_id}")
async def list_conversations(model_id: str):
    validate_model_id(model_id)
    mem = ModelMemory(safe_model_db_path(model_id))
    return mem.get_conversations()


@app.get("/api/conversations/{model_id}/{conv_id}")
async def get_conversation(model_id: str, conv_id: str):
    validate_model_id(model_id)
    validate_conversation_id(conv_id)
    mem = ModelMemory(safe_model_db_path(model_id))
    msgs = mem.get_conversation(conv_id)
    if not msgs:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return msgs


@app.delete("/api/conversations/{model_id}/{conv_id}")
async def delete_conversation(model_id: str, conv_id: str):
    validate_model_id(model_id)
    validate_conversation_id(conv_id)
    mem = ModelMemory(safe_model_db_path(model_id))
    mem.delete_conversation(conv_id)
    return {"status": "deleted"}
