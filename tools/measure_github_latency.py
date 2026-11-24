import asyncio
import functools
import json
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

import httpx
from app.agent import github_code_qa as qa

metrics = {
    "phase_seconds": {},
    "http_post_seconds": [],
    "ollama": {},
    "prompt_chars": None,
    "evidence_items": None,
    "approval_wait_seconds": 0.0,
}

def measure_sync(name, fn):
    @functools.wraps(fn)
    def wrapped(*args, **kwargs):
        start = time.perf_counter()
        try:
            return fn(*args, **kwargs)
        finally:
            metrics["phase_seconds"][name] = round(
                time.perf_counter() - start, 3
            )
    return wrapped

def measure_async(name, fn):
    @functools.wraps(fn)
    async def wrapped(*args, **kwargs):
        if name == "explain_code":
            if args and isinstance(args[0], str):
                metrics["prompt_chars"] = len(args[0])
            if len(args) > 1 and isinstance(args[1], list):
                metrics["evidence_items"] = len(args[1])

        start = time.perf_counter()
        try:
            return await fn(*args, **kwargs)
        finally:
            metrics["phase_seconds"][name] = round(
                time.perf_counter() - start, 3
            )
    return wrapped

qa.collect_evidence = measure_sync(
    "collect_evidence", qa.collect_evidence
)

if hasattr(qa, "build_ast_context"):
    qa.build_ast_context = measure_sync(
        "build_ast_context", qa.build_ast_context
    )

qa.explain_code = measure_async(
    "explain_code", qa.explain_code
)

original_post = httpx.AsyncClient.post

async def measured_post(self, *args, **kwargs):
    url = str(args[0] if args else kwargs.get("url", ""))
    parsed = urlparse(url)
    is_ollama = (
        parsed.hostname in ("localhost", "127.0.0.1", "::1")
        and parsed.port == 11434
    )

    start = time.perf_counter()
    try:
        response = await original_post(self, *args, **kwargs)
        return response
    finally:
        elapsed = round(time.perf_counter() - start, 3)
        metrics["http_post_seconds"].append(elapsed)

        if is_ollama and "response" in locals():
            try:
                data = response.json()
                if isinstance(data, dict):
                    for name in (
                        "total_duration",
                        "load_duration",
                        "prompt_eval_duration",
                        "eval_duration",
                    ):
                        value = data.get(name)
                        if isinstance(value, (int, float)):
                            metrics["ollama"][name + "_seconds"] = (
                                round(value / 1_000_000_000, 3)
                            )

                    for name in ("prompt_eval_count", "eval_count"):
                        value = data.get(name)
                        if isinstance(value, int):
                            metrics["ollama"][name] = value
            except (ValueError, TypeError):
                pass

httpx.AsyncClient.post = measured_post

def confirm(*args):
    start = time.perf_counter()
    print("GitHub analysis approval requested.")
    print("Request:", str(args[0])[:300] if args else "unknown")

    try:
        accepted = input("Approve? [y/N]: ").strip().lower() == "y"
    except (EOFError, KeyboardInterrupt):
        accepted = False
    finally:
        metrics["approval_wait_seconds"] += (
            time.perf_counter() - start
        )

    return accepted

async def main():
    question = "Explain run_agent() in app/agent/core.py"

    started = time.perf_counter()
    result = await qa.run_question(question, confirm)
    elapsed = time.perf_counter() - started

    metrics["total_seconds"] = round(elapsed, 3)
    metrics["processing_seconds"] = round(
        max(0, elapsed - metrics["approval_wait_seconds"]), 3
    )
    metrics["approval_wait_seconds"] = round(
        metrics["approval_wait_seconds"], 3
    )

    metrics["status"] = result.get("status")
    metrics["review_status"] = result.get("answer_review_status")

    verification = result.get("verification") or {}
    metrics["citation_status"] = verification.get("citation_status")

    audit = result.get("answer_audit") or {}
    metrics["risk_reasons"] = audit.get("risk_reasons", [])

    manifest = result.get("evidence_manifest") or []
    metrics["github_files"] = len(manifest)

    folder = Path("perf_reports")
    folder.mkdir(exist_ok=True)

    filename = folder / (
        "github_baseline_" +
        datetime.now().strftime("%Y%m%d_%H%M%S") +
        ".json"
    )

    filename.write_text(
        json.dumps(metrics, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print("\n=== PERFORMANCE REPORT ===")
    print(json.dumps(metrics, indent=2, ensure_ascii=False))
    print("REPORT FILE:", filename)

if __name__ == "__main__":
    asyncio.run(main())
