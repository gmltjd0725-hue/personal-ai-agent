
from app.agent.evidence_record import create_evidence


def github_sources_to_evidence(
    repository,
    sources,
    revision=None,
):
    if not isinstance(repository, str) or not repository.strip():
        raise ValueError("Repository is required")

    if not isinstance(sources, dict):
        raise TypeError("Sources must be a dictionary")

    if revision is not None and not isinstance(revision, str):
        raise TypeError("Revision must be a string or None")

    records = []

    for path, content in sorted(sources.items()):
        if not isinstance(path, str) or not path.strip():
            continue
        if not isinstance(content, str) or not content.strip():
            continue

        records.append(create_evidence(
            source_type="github_code",
            source=repository,
            content=content,
            location=path,
            revision=revision,
        ))

    return records
