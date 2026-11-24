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
