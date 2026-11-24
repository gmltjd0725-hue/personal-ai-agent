import os

AST_START = "\n\n[AST STATIC SOURCE ANALYSIS]\n"
AST_END = "only when supported by the source code."

GUIDANCE = (
    "\n\n[FINAL ANSWER REQUIREMENTS]\n"
    "Answer entirely in Korean (Hangul). "
    "Use English only for identifiers and API names. "
    "Use supplied source evidence only. "
    "Distinguish conditional from unconditional behavior. "
    "Never invent code facts, citations or runtime results. "
    "If evidence is insufficient, say so clearly."
)

def prepare_fast_korean_question(question):
    if os.getenv("AGENT_FAST_KOREAN_PROMPT") != "1":
        return question

    if not isinstance(question, str):
        return question

    if question.count(AST_START) != 1:
        return question

    before, remainder = question.split(AST_START, 1)

    if remainder.count(AST_END) != 1:
        return question

    _, after = remainder.split(AST_END, 1)

    candidate = before.rstrip() + after + GUIDANCE

    return candidate if len(candidate) < len(question) else question
