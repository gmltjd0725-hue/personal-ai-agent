from fastapi import FastAPI

app = FastAPI(
    title="Personal AI Agent",
    version="0.1.0"
)

@app.get("/")
def root():
    return {
        "message": "Personal AI Agent Server",
        "status": "running"
    }

@app.get("/health")
def health():
    return {"status": "ok"}

from pydantic import BaseModel
from fastapi import HTTPException
import httpx
from app.model.ollama_client import ask_ollama


class ChatRequest(BaseModel):
    message: str


@app.post("/chat")
async def chat(request: ChatRequest):
    try:
        answer = await ask_ollama(request.message)
        return {
            "model": "qwen2.5:1.5b",
            "response": answer
        }
    except httpx.HTTPError:
        raise HTTPException(
            status_code=503,
            detail="Ollama 모델에 연결할 수 없습니다."
        )

# STEP 18: AI Agent Preview API
from app.api.agent_preview import router as agent_preview_router
app.include_router(agent_preview_router)


# STEP 19: Approval-gated file reading
from app.api.agent_execute import router as agent_execute_router
app.include_router(agent_execute_router)


# STEP 22: Batch API
from app.api.agent_batch import router as agent_batch_router
app.include_router(agent_batch_router)


# GITHUB_WEB_UI_V1
from pathlib import Path as _UIPath
from fastapi.responses import FileResponse
from app.api.github_fast_api import router as github_fast_router

app.include_router(github_fast_router)

@app.get("/ui", include_in_schema=False)
def github_web_ui():
    response = FileResponse(
        _UIPath(__file__).resolve().parent / "static" / "index.html",
        media_type="text/html",
    )
    response.headers["Content-Security-Policy"] = (
        "default-src 'none'; script-src 'self'; "
        "style-src 'unsafe-inline'; connect-src 'self'; "
        "base-uri 'none'; frame-ancestors 'none'"
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response

@app.get("/ui/assets/app.js", include_in_schema=False)
def github_web_js():
    return FileResponse(
        _UIPath(__file__).resolve().parent / "static" / "ui.js",
        media_type="text/javascript",
    )
