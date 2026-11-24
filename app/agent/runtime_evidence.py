
import json

from app.agent.evidence_record import create_evidence


def capture_tool_evidence(name, arguments, result):
    if not isinstance(name, str) or not name.strip():
        raise ValueError("Tool name required")

    if isinstance(result, str):
        content = result
    else:
        content = json.dumps(
            result,
            ensure_ascii=False,
            default=str,
        )

    if not content:
        content = "<empty tool output>"

    truncated = len(content) > 100000
    captured = content[:100000]

    records = [
        create_evidence(
            source_type="tool_result",
            source=name,
            content=captured,
        )
    ]

    if name == "read_workspace_file" and isinstance(arguments, dict):
        filename = arguments.get("filename")

        if isinstance(filename, str) and filename.strip():
            records.append(create_evidence(
                source_type="local_file",
                source="read_workspace_file",
                content=captured,
                location=filename,
            ))

    return [
        {
            "evidence_id": record.evidence_id,
            "source_type": record.source_type,
            "source": record.source,
            "location": record.location,
            "revision": record.revision,
            "verification_status": record.verification_status,
            "content_chars": len(record.content),
            "truncated": truncated,
        }
        for record in records
    ]
