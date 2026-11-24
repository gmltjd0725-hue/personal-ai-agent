import tempfile
from pathlib import Path
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor

from app.agent.multi_step_executor import create_batch_plan
from app.agent.approval_gate import approve_plan
from app.agent.plan_integrity import (
    create_approval_record,
    plan_fingerprint,
)
from app.agent.persistent_executor import (
    execute_persistent_plan,
    get_approval_state,
)


passed = 0
total = 9


def check(label, condition):
    global passed

    if condition:
        passed += 1
        print("PASS:", label)
    else:
        print("FAIL:", label)


def make_approved_plan():
    plan = create_batch_plan(
        "notes.md, report.txt 파일 순서대로 읽어줘"
    )
    decision = approve_plan(plan, True)

    if not decision.approved:
        raise RuntimeError("Test approval failed")

    return plan, create_approval_record(plan)


def blocked(action):
    try:
        action()
        return False
    except PermissionError:
        return True


def main():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        workspace = root / "workspace"
        workspace.mkdir()

        (workspace / "notes.md").write_text(
            "NOTES", encoding="utf-8"
        )
        (workspace / "report.txt").write_text(
            "REPORT", encoding="utf-8"
        )

        db = root / "ledger.db"

        with patch(
            "app.agent.guarded_executor.WORKSPACE",
            workspace.resolve(),
        ):
            # 1. First approved execution
            plan, record = make_approved_plan()
            fingerprint = plan_fingerprint(plan)

            result = execute_persistent_plan(
                plan, record, db
            )

            check(
                "Approved execution succeeds",
                result["status"] == "success"
                and result["completed_steps"] == 2,
            )

            # 2. SQLite persisted state
            check(
                "Completed approval saved in SQLite",
                get_approval_state(db, fingerprint)
                == "succeeded",
            )

            # 3. Reuse blocked
            check(
                "Duplicate approval blocked",
                blocked(
                    lambda: execute_persistent_plan(
                        plan, record, db
                    )
                ),
            )

            # 4. Reconnect to same DB
            check(
                "Persisted state survives reconnect",
                get_approval_state(
                    Path(str(db)), fingerprint
                ) == "succeeded",
            )

            # 5. Changed plan rejected
            plan2, record2 = make_approved_plan()
            plan2.steps[1].description = (
                "Read workspace file: secret.txt"
            )

            check(
                "Modified plan blocked",
                blocked(
                    lambda: execute_persistent_plan(
                        plan2, record2, db
                    )
                ),
            )

            # 6. A different approved plan succeeds
            plan3, record3 = make_approved_plan()
            result = execute_persistent_plan(
                plan3, record3, db
            )

            check(
                "New approved plan succeeds",
                result["status"] == "success",
            )

            # 7. Failed execution recorded
            plan4, record4 = make_approved_plan()
            hash4 = plan_fingerprint(plan4)

            def fail_read(filename):
                if filename == "report.txt":
                    raise OSError("Simulated failure")
                return "OK"

            with patch(
                "app.agent.multi_step_executor.read_validated_file",
                side_effect=fail_read,
            ):
                result = execute_persistent_plan(
                    plan4, record4, db
                )

            check(
                "Failed execution recorded",
                result["status"] == "failed"
                and get_approval_state(db, hash4)
                == "failed",
            )

            # 8. Failed approval cannot replay
            check(
                "Failed approval replay blocked",
                blocked(
                    lambda: execute_persistent_plan(
                        plan4, record4, db
                    )
                ),
            )

            # 9. Concurrent reuse protection
            plan5, record5 = make_approved_plan()

            def run_once(_):
                try:
                    result = execute_persistent_plan(
                        plan5, record5, db
                    )
                    return result["status"]
                except PermissionError:
                    return "blocked"

            with ThreadPoolExecutor(max_workers=2) as pool:
                outcomes = list(pool.map(run_once, range(2)))

            check(
                "Concurrent duplicate execution blocked",
                sorted(outcomes) == ["blocked", "success"],
            )

    print(f"\nRESULT: {passed}/{total}")

    if passed != total:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
