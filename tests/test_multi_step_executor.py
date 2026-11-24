import tempfile
from pathlib import Path
from unittest.mock import patch

from app.agent.multi_step_executor import (
    parse_batch_request,
    create_batch_plan,
    execute_multi_step,
    run_batch_plan,
)
from app.agent.plan_integrity import (
    plan_fingerprint,
    create_approval_record,
)
from app.agent.approval_gate import approve_plan


passed = 0
total = 10


def check(name, condition):
    global passed

    if condition:
        passed += 1
        print("PASS:", name)
    else:
        print("FAIL:", name)


def rejected_request(message):
    try:
        parse_batch_request(message)
        return False
    except ValueError:
        return True


def approve_locally(plan):
    decision = approve_plan(plan, True)

    if not decision.approved:
        raise RuntimeError("Could not approve test plan")

    return create_approval_record(plan)


def run_tests():
    with tempfile.TemporaryDirectory() as tmp:
        workspace = Path(tmp).resolve()

        (workspace / "notes.md").write_text(
            "NOTES", encoding="utf-8"
        )
        (workspace / "report.txt").write_text(
            "REPORT", encoding="utf-8"
        )
        (workspace / "third.txt").write_text(
            "THIRD", encoding="utf-8"
        )

        with patch(
            "app.agent.guarded_executor.WORKSPACE",
            workspace,
        ):
            # 1. Two files parsed
            check(
                "Two-file request parsed",
                parse_batch_request(
                    "notes.md, report.txt 파일 순서대로 읽어줘"
                ) == ["notes.md", "report.txt"],
            )

            # 2. Three files parsed
            check(
                "Three-file request parsed",
                len(parse_batch_request(
                    "notes.md, report.txt, third.txt "
                    "파일 순서대로 읽어줘"
                )) == 3,
            )

            # 3. Path traversal blocked
            check(
                "Path traversal blocked",
                rejected_request(
                    "../secret.txt, notes.md 파일 순서대로 읽어줘"
                ),
            )

            # 4. Too many files blocked
            check(
                "Step limit enforced",
                rejected_request(
                    "a.txt, b.txt, c.txt, d.txt "
                    "파일 순서대로 읽어줘"
                ),
            )

            # 5. Unsupported command blocked
            check(
                "Unsupported operation blocked",
                rejected_request(
                    "notes.md 파일 삭제해줘"
                ),
            )

            # 6. User rejects
            plan = create_batch_plan(
                "notes.md, report.txt 파일 순서대로 읽어줘"
            )

            with patch("builtins.input", return_value="NO"):
                result = run_batch_plan(plan)

            check(
                "Denied approval prevents execution",
                result["status"] == "denied"
                and result["completed_steps"] == 0,
            )

            # 7. Approved sequential reads
            plan = create_batch_plan(
                "notes.md, report.txt 파일 순서대로 읽어줘"
            )
            confirmation = (
                "APPROVE " + plan_fingerprint(plan)[:12]
            )

            with patch(
                "builtins.input",
                return_value=confirmation,
            ):
                result = run_batch_plan(plan)

            check(
                "Approved two-step execution",
                result["status"] == "success"
                and [item["content"] for item in result["results"]]
                == ["NOTES", "REPORT"],
            )

            # 8. Approval cannot be reused
            record = create_approval_record(plan)

            try:
                execute_multi_step(plan, record)
                replay_blocked = False
            except PermissionError:
                replay_blocked = True

            check(
                "Approval replay blocked",
                replay_blocked,
            )

            # 9. Plan tampering blocked
            tampered = create_batch_plan(
                "notes.md, report.txt 파일 순서대로 읽어줘"
            )
            tampered_record = approve_locally(tampered)

            tampered.steps[1].description = (
                "Read workspace file: secret.txt"
            )

            try:
                execute_multi_step(tampered, tampered_record)
                tamper_blocked = False
            except PermissionError:
                tamper_blocked = True

            check(
                "Plan tampering blocked",
                tamper_blocked,
            )

            # 10. Failure stops subsequent operations
            plan = create_batch_plan(
                "notes.md, report.txt, third.txt "
                "파일 순서대로 읽어줘"
            )
            record = approve_locally(plan)
            called = []

            def fake_read(filename):
                called.append(filename)

                if filename == "report.txt":
                    raise OSError("Simulated read failure")

                return "OK"

            with patch(
                "app.agent.multi_step_executor.read_validated_file",
                side_effect=fake_read,
            ):
                result = execute_multi_step(plan, record)

            check(
                "Failure stops remaining steps",
                result["status"] == "failed"
                and result["completed_steps"] == 1
                and result["failed_step"] == 2
                and called == ["notes.md", "report.txt"],
            )

    print(f"\nRESULT: {passed}/{total}")

    if passed != total:
        raise SystemExit(1)


if __name__ == "__main__":
    run_tests()
