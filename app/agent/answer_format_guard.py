import re


def inspect_code_explanation_format(answer):
    risks = []

    if not isinstance(answer, str) or not answer.strip():
        return ["Empty AI explanation"]

    text = answer.strip()

    if re.match(r"^```(?:python|py)\b", text, re.I):
        risks.append(
            "AI generated Python code instead of an explanation"
        )

    hangul_count = sum(
        0xAC00 <= ord(char) <= 0xD7A3
        for char in text
    )

    if hangul_count == 0:
        risks.append(
            "Korean explanation required but no Hangul found"
        )

    return risks
