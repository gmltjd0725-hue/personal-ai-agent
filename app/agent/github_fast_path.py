
import re
import time

from app.agent.github_code_qa import (
    collect_evidence,
    parse_question,
)
from app.agent.code_fact_extractor import extract_function_facts
from app.agent.github_revision_verifier import verify_source_revisions
from app.agent.github_source_presenter import build_github_report


async def run_fast_question(message, confirm):
    try:
        question = parse_question(message)
    except (TypeError, ValueError):
        return {"status": "rejected", "model_called": False}

    match = re.findall(
        r"\b([A-Za-z_]\w*)\s*\(\)",
        question.question,
    )

    filenames = tuple(question.filenames)

    if len(set(match)) != 1 or len(filenames) != 1:
        return {
            "status": "unsupported",
            "reason": "One explicit function and filename required",
            "model_called": False,
        }

    function = match[0]
    filename = filenames[0]

    token = "APPROVE GitHub Fast Path"

    if not confirm(question, token):
        return {"status": "denied", "model_called": False}

    started = time.perf_counter()

    try:
        sources = {}
        search = collect_evidence(
            question,
            source_sink=sources,
        )

        candidates = []

        for path, source in sources.items():
            if path.rsplit("/", 1)[-1] != filename:
                continue

            if not isinstance(source, str) or not path.endswith(".py"):
                continue

            facts = extract_function_facts(source, function, path)

            if facts.get("status") == "analyzed":
                candidates.append((path, facts))

        if len(candidates) != 1:
            return {
                "status": "unsupported",
                "reason": "A unique source function was not found",
                "model_called": False,
            }

        path, facts = candidates[0]

        revisions = verify_source_revisions(sources)
        revision = revisions.get(path)

        repository = search.get("repository")

        if not isinstance(repository, str):
            raise ValueError("Missing GitHub repository")

        lines = [
            f"{path}:{facts['definition_line']} - {function}()",
            (
                "Function type: async"
                if facts["is_async"]
                else "Function type: sync"
            ),
        ]

        for item in facts["calls"]:
            lines.append(
                f"CALL {path}:{item['line']} {item['expression']}"
            )

        for item in facts["conditions"]:
            lines.append(
                f"CONDITION {path}:{item['line']} {item['condition']}"
            )

        for item in facts["returns"]:
            lines.append(
                f"RETURN {path}:{item['line']} {item['expression']}"
            )

        manifest = [{
            "source_type": "github_code",
            "source": repository,
            "location": path,
            "revision": revision,
        }]

        report = build_github_report(
            "\n".join(lines),
            manifest,
        )

        return {
            "status": "success",
            "mode": "github_fast_path",
            "answer": report,
            "evidence_manifest": manifest,
            "model_called": False,
            "semantic_truth_verified": False,
            "analysis_scope": "static_source_only",
            "elapsed_ms": round(
                (time.perf_counter() - started) * 1000,
                1,
            ),
        }

    except Exception as exc:
        return {
            "status": "failed",
            "error": type(exc).__name__,
            "model_called": False,
            "semantic_truth_verified": False,
        }
