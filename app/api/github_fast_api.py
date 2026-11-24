
import ipaddress
import re
import secrets
import threading
import time
from dataclasses import dataclass
from urllib.parse import urlsplit

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from app.agent.github_code_qa import parse_question
from app.agent.github_fast_path import run_fast_question


router = APIRouter(prefix="/github-fast", tags=["GitHub Fast Path"])

TTL_SECONDS = 300
_lock = threading.Lock()
_pending = {}


@dataclass
class PendingAnalysis:
    question: str
    confirmation: str
    expires_at: float


class PrepareRequest(BaseModel):
    question: str = Field(min_length=1, max_length=500)


class ExecuteRequest(BaseModel):
    task_id: str = Field(min_length=1, max_length=200)
    confirmation: str = Field(min_length=1, max_length=100)
    language: str = Field(default="ko", pattern="^(ko|en|ja)$")


def _is_loopback(host):
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except (ValueError, TypeError):
        return False


def _require_local(request):
    client = request.client
    if client is None or not _is_loopback(client.host):
        raise HTTPException(status_code=403, detail="Local access only")

    host = request.url.hostname
    if not _is_loopback(host):
        raise HTTPException(status_code=403, detail="Local host only")

    origin = request.headers.get("origin")
    if origin:
        parsed = urlsplit(origin)
        if (
            parsed.scheme != request.url.scheme
            or parsed.netloc != request.url.netloc
        ):
            raise HTTPException(status_code=403, detail="Origin rejected")


@router.post("/prepare")
async def prepare(request: Request, body: PrepareRequest):
    _require_local(request)

    try:
        parsed = parse_question(body.question)

        names = set(re.findall(
            r"\b([A-Za-z_]\w*)\s*\(\)",
            parsed.question,
        ))
        filenames = tuple(parsed.filenames)

        if len(names) != 1 or len(filenames) != 1:
            raise ValueError("Explicit function and file required")

    except (ValueError, TypeError):
        raise HTTPException(
            status_code=422,
            detail="Specify one Python function and its file",
        )

    task_id = secrets.token_urlsafe(24)
    confirmation = "APPROVE " + secrets.token_hex(8)

    with _lock:
        now = time.monotonic()

        for old_id, pending in list(_pending.items()):
            if pending.expires_at <= now:
                del _pending[old_id]

        _pending[task_id] = PendingAnalysis(
            question=body.question,
            confirmation=confirmation,
            expires_at=now + TTL_SECONDS,
        )

    return {
        "status": "awaiting_approval",
        "task_id": task_id,
        "question": body.question,
        "confirmation": confirmation,
        "expires_in_seconds": TTL_SECONDS,
        "executed": False,
    }


@router.post("/execute")
async def execute(request: Request, body: ExecuteRequest):
    _require_local(request)

    with _lock:
        pending = _pending.get(body.task_id)

        if pending is None:
            raise HTTPException(
                status_code=404,
                detail="Task not found or already used",
            )

        if time.monotonic() >= pending.expires_at:
            del _pending[body.task_id]
            raise HTTPException(
                status_code=410,
                detail="Approval expired",
            )

        if not secrets.compare_digest(
            body.confirmation, pending.confirmation
        ):
            raise HTTPException(
                status_code=403,
                detail="Confirmation mismatch",
            )

        # Consume before any GitHub work begins.
        del _pending[body.task_id]

    # The web approval is complete. Reuse the existing Fast Path.
    result = await run_fast_question(
        pending.question,
        lambda question, token: True,
    )

    # GITHUB_RESULT_LANGUAGE_V2
    if result.get("status") == "success":
        from app.agent.github_report_i18n import (
            localize_existing_github_report,
        )

        result = dict(result)
        result["answer"] = localize_existing_github_report(
            result["answer"],
            body.language,
        )
        result["language"] = body.language

    return result
