
# UNIFIED_PIPELINE_V1
import argparse
import asyncio
import json

from app.agent.request_router import (
    choose_route,
    clean_question,
    dispatch_question,
)

FACT_TAG = "[SOURCE FACTS - REMOTE GITHUB]"
AI_TAG = "[AI EXPLANATION - NOT FULLY VERIFIED]"
MAX_STEPS = 5


# STEP 10: Explicit multi-step planning
def plan_request(request):
    if not isinstance(request, str) or not request.strip():
        raise ValueError("Request must be nonempty")

    lines = [
        line.strip()
        for line in request.splitlines()
        if line.strip()
    ]

    if len(lines) > MAX_STEPS:
        raise ValueError("Maximum 5 steps")

    if len(lines) > 1 and not all(
        line.lower().startswith(("/github ", "/agent "))
        for line in lines
    ):
        raise ValueError(
            "Each multi-step line needs /github or /agent"
        )

    steps = []

    for index, line in enumerate(lines, 1):
        cleaned = clean_question(line)

        if not cleaned:
            raise ValueError("Empty step")

        steps.append({
            "id": index,
            "question": line,
            "route": choose_route(line),
            "cleaned_question": cleaned,
        })

    return steps


# STEP 9: Unified response format
# STEP 11: Separate source facts from unverified AI text
def normalize_response(route, raw):
    if not isinstance(raw, dict):
        return {
            "status": "failed",
            "route": route,
            "review_status": "execution_failed",
            "semantic_truth_verified": False,
            "source_facts": "",
            "display_answer": "Invalid execution result.",
            "evidence_manifest": [],
        }

    if route == "github_code_qa":
        status = (
            "completed"
            if raw.get("status") == "success"
            else "failed"
        )

        whole = raw.get("answer", "")
        if not isinstance(whole, str):
            whole = ""

        draft = raw.get("model_answer", whole)
        if not isinstance(draft, str):
            draft = ""

        source_facts = ""

        if whole.startswith(FACT_TAG) and AI_TAG in whole:
            source_facts = whole.split(AI_TAG, 1)[0].strip()

        review = raw.get(
            "answer_review_status", "review_required"
        )

        if review not in (
            "attention_required",
            "review_required",
        ):
            review = "review_required"

    elif route == "general_agent":
        status = (
            "completed"
            if "response" in raw
            else "failed"
        )

        draft = raw.get("response", "")
        if not isinstance(draft, str):
            draft = ""

        source_facts = ""
        review = "review_required"

    else:
        raise ValueError("Unknown agent route")

    manifest = raw.get("evidence_manifest", [])

    if not isinstance(manifest, list):
        manifest = []

    if status == "failed":
        review = "execution_failed"
        display = (
            "Execution failed. "
            "No verified answer is available."
        )

    elif review == "attention_required":
        display = (
            "[EVIDENCE REVIEW REQUIRED]\n"
            "AI explanation withheld due to detected risks.\n\n"
            + (
                source_facts
                if source_facts
                else "No static source facts available."
            )
        )

    else:
        display = (
            (source_facts + "\n\n" if source_facts else "")
            + "[UNVERIFIED AI EXPLANATION]\n"
            + (
                draft
                if draft
                else "No AI explanation available."
            )
        )

    # GITHUB_KOREAN_REPORT_V1
    if (
        route == "github_code_qa"
        and status == "completed"
        and review == "attention_required"
        and source_facts
    ):
        from app.agent.github_source_presenter import (
            build_github_report
        )
        try:
            display = build_github_report(
                source_facts,
                raw.get("evidence_manifest") or [],
            )
        except (ValueError, TypeError):
            pass

    return {
        "status": status,
        "route": route,
        "review_status": review,
        "semantic_truth_verified": False,
        "source_facts": source_facts,
        "display_answer": display,
        "draft_answer": (
            draft
            if review != "attention_required"
            else None
        ),

        # AUDIT_DIAGNOSTICS_V1
        "diagnostics": {
            "answer_review_status": raw.get(
                "answer_review_status"
            ),
            "verification": raw.get("verification"),
            "answer_audit": raw.get("answer_audit"),
            "risk_reasons": raw.get("risk_reasons"),
        },
        "evidence_manifest": manifest,
    }


# STEP 10: Sequential execution with approval
async def run_pipeline(request, approve=None, confirm=None):
    steps = plan_request(request)

    if approve is None:
        return {
            "execution": "not_started",
            "plan": steps,
            "results": [],
        }

    results = []

    for step in steps:
        if approve(step) is not True:
            results.append({
                "step": step["id"],
                "status": "not_approved",
            })
            break

        try:
            dispatched = await dispatch_question(
                step["question"],
                confirm=confirm,
            )

            if not isinstance(dispatched, dict):
                raise TypeError("Invalid dispatch result")

            normalized = normalize_response(
                step["route"],
                dispatched.get("result"),
            )

            results.append({
                "step": step["id"],
                **normalized,
            })

            if normalized["status"] != "completed":
                break

        except Exception as exc:
            results.append({
                "step": step["id"],
                "status": "failed",
                "error_type": type(exc).__name__,
            })
            break

    return {
        "execution": "finished",
        "plan": steps,
        "results": results,
    }



# SAFE_APPROVAL_INPUT_V1
def safe_approval_input(prompt):
    try:
        return input(prompt)
    except (EOFError, KeyboardInterrupt):
        print("\nApproval input unavailable: DENIED")
        return "n"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("request")
    parser.add_argument("--run", action="store_true")
    args = parser.parse_args()

    if not args.run:
        outcome = asyncio.run(
            run_pipeline(args.request)
        )
        print(json.dumps(
            outcome,
            ensure_ascii=False,
            indent=2,
        ))
        return

    def approve(step):
        print(
            f"Step {step['id']}: "
            f"{step['route']} - "
            f"{step['cleaned_question']}"
        )
        print("This may execute agent tools.")
        return (
            safe_approval_input("Approve step? [y/N]: ")
            .strip().lower() == "y"
        )

    def confirm(question, token):
        print("Confirmation:", question, token)
        return (
            safe_approval_input("Confirm? [y/N]: ")
            .strip().lower() == "y"
        )

    outcome = asyncio.run(
        run_pipeline(
            args.request,
            approve=approve,
            confirm=confirm,
        )
    )

    print(json.dumps(
        outcome,
        ensure_ascii=False,
        indent=2,
    ))


if __name__ == "__main__":
    main()
