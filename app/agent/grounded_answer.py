import hmac
import re
import secrets
import time

from app.agent.workspace_search import search_workspace
from app.agent.search_summary import summarize_matches


MAX_EVIDENCE = 12


def parse_request(message):
    if not isinstance(message, str):
        raise ValueError("Request must be text")

    match = re.fullmatch(
        r"전체 파일에서\s+(.{1,80}?)\s+검색하고\s+근거 검증해줘",
        message.strip(),
    )

    if not match:
        raise ValueError("Unsupported request")

    keyword = match.group(1).strip()

    if not keyword:
        raise ValueError("Empty keyword")

    return keyword


def verify_citations(answer, evidence):
    # Verify citation identifiers, not factual truth.
    cited = [
        int(value)
        for value in re.findall(r"(?<![\w\]\)])\[(\d+)\]", answer)
    ]

    valid_ids = set(range(1, len(evidence) + 1))
    invalid = sorted(set(cited) - valid_ids)
    valid = sorted(set(cited) & valid_ids)

    return {
        "cited_ids": valid,
        "invalid_ids": invalid,
        "citation_status": (
            "invalid" if invalid
            else "present" if valid
            else "missing"
        ),
        "semantic_truth_verified": False,
    }


async def run_grounded_query(message, confirm):
    try:
        keyword = parse_request(message)
    except (ValueError, TypeError):
        return {
            "status": "rejected",
            "executed": False,
        }

    token = "APPROVE " + secrets.token_hex(6)

    if not confirm(keyword, token):
        return {
            "status": "denied",
            "executed": False,
        }

    start = time.perf_counter()

    try:
        search = search_workspace(keyword)
        evidence = search["matches"][:MAX_EVIDENCE]

        sources = [
            {
                "id": index,
                "filename": match["filename"],
                "line": match["line"],
                "text": match["text"],
            }
            for index, match in enumerate(
                evidence, start=1
            )
        ]

        if not sources:
            return {
                "status": "no_matches",
                "executed": True,
                "sources": [],
                "ai_called": False,
            }

        answer = await summarize_matches(
            keyword,
            evidence,
        )

        verification = verify_citations(
            answer,
            evidence,
        )

        elapsed = (
            time.perf_counter() - start
        ) * 1000

        return {
            "status": "success",
            "executed": True,
            "keyword": keyword,
            "ai_answer": answer,
            "sources": sources,
            "verification": verification,
            "elapsed_ms": round(elapsed, 1),
            "truncated": (
                search["truncated"]
                or len(search["matches"]) > MAX_EVIDENCE
            ),
        }

    except Exception as exc:
        return {
            "status": "failed",
            "executed": True,
            "error": type(exc).__name__,
        }


def interactive_confirm(keyword, token):
    print("\n=== AI 근거 검증 승인 ===")
    print("검색어:", keyword)
    print("작업: 파일 검색 및 Ollama 요약")
    print("대상: 허용된 작업 폴더")
    print("승인 문구:", token)

    answer = input("승인 문구 입력: ").strip()
    return hmac.compare_digest(answer, token)
