
from dataclasses import dataclass, asdict
from hashlib import sha256
from typing import Optional

SUPPORTED_TYPES = frozenset({
    "github_code",
    "local_file",
    "memory",
    "tool_result",
})


@dataclass(frozen=True)
class EvidenceRecord:
    evidence_id: str
    source_type: str
    source: str
    content: str
    location: str
    revision: Optional[str]
    verification_status: str = "not_verified"

    def to_dict(self):
        return asdict(self)


def create_evidence(
    source_type,
    source,
    content,
    location="",
    revision=None,
):
    if source_type not in SUPPORTED_TYPES:
        raise ValueError("Unsupported evidence type")

    if not isinstance(source, str) or not source.strip():
        raise ValueError("Source must be a nonempty string")

    if not isinstance(content, str) or not content.strip():
        raise ValueError("Content must be a nonempty string")

    if not isinstance(location, str):
        raise TypeError("Location must be a string")

    if revision is not None and not isinstance(revision, str):
        raise TypeError("Revision must be a string or None")

    identity = repr((
        source_type,
        source,
        location,
        revision,
        content,
    ))

    identifier = sha256(identity.encode("utf-8")).hexdigest()[:16]

    return EvidenceRecord(
        evidence_id=identifier,
        source_type=source_type,
        source=source,
        content=content,
        location=location,
        revision=revision,
    )
