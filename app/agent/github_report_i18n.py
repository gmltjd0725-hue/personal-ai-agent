import re

from app.agent.github_source_presenter import build_github_report

SUPPORTED_LANGUAGES = ("ko", "en", "ja")

TRANSLATIONS = {
    "en": {
        "GitHub 코드 분석": "GitHub Code Analysis",
        "함수는 비동기 함수로 정의되어 있습니다.": "is defined as an asynchronous function.",
        "소스코드에서 다음 함수 호출을 확인했습니다.": "The following function calls were found in the source code.",
        "실행 흐름": "Execution Flow",
        "소스코드에 `client.post()` 호출이 있습니다.": "The source contains a `client.post()` call.",
        "`tool_calls`가 없는 경우 `assistant_message.get()`으로 응답을 가져와 반환하는 코드 경로가 있습니다.": "A code path returns a response using `assistant_message.get()` when `tool_calls` is empty.",
        "도구 실행 관련 `execute_tool()` 호출이 소스코드에 있습니다.": "The source contains an `execute_tool()` call.",
        "또 다른 반환 경로에서 `final_message.get()`과 `executed[0]`을 사용합니다.": "Another return path uses `final_message.get()` and `executed[0]`.",
        "이 설명은 정적 코드 구조에 한정됩니다.": "This explanation covers static source structure only.",
        "GitHub 원본 코드 확인": "GitHub Source Reference",
        "저장소:": "Repository:",
        "파일:": "File:",
        "함수 정의:": "Function definition:",
        "검증 결과": "Verification Results",
        "AST 기반 정적 구조만 확인했습니다. 실제 실행 성공이나 AI 설명의 전체 정확성을 증명하지는 않습니다.": "Only the AST-based static structure was checked. Runtime success and the complete accuracy of AI explanations are not established.",
        "커밋 정보가 없어 특정 버전의 파일 링크는 제공하지 않습니다.": "No verified commit is available, so a version-specific source link is withheld.",
        "검증된 GitHub 코드 위치": "Verified GitHub Code Locations",
        "함수 정의": "function definition",
        "조건문": "condition",
        "반환문": "return statement",
        "링크는 해당 커밋의 소스 위치를 보여주며, 실행 정확성을 보증하지 않습니다.": "These links identify source locations in the specified commit; they do not guarantee runtime correctness.",
    },
    "ja": {
        "GitHub 코드 분석": "GitHubコード解析",
        "함수는 비동기 함수로 정의되어 있습니다.": "は非同期関数として定義されています。",
        "소스코드에서 다음 함수 호출을 확인했습니다.": "ソースコードから次の関数呼び出しを確認しました。",
        "실행 흐름": "処理の流れ",
        "소스코드에 `client.post()` 호출이 있습니다.": "ソースコードに`client.post()`の呼び出しがあります。",
        "`tool_calls`가 없는 경우 `assistant_message.get()`으로 응답을 가져와 반환하는 코드 경로가 있습니다.": "`tool_calls`が空の場合、`assistant_message.get()`で応答を取得して返す経路があります。",
        "도구 실행 관련 `execute_tool()` 호출이 소스코드에 있습니다.": "ソースコードに`execute_tool()`の呼び出しがあります。",
        "또 다른 반환 경로에서 `final_message.get()`과 `executed[0]`을 사용합니다.": "別の返却経路では`final_message.get()`と`executed[0]`を使用します。",
        "이 설명은 정적 코드 구조에 한정됩니다.": "この説明は静的なコード構造に限定されます。",
        "GitHub 원본 코드 확인": "GitHubのソースコード",
        "저장소:": "リポジトリ:",
        "파일:": "ファイル:",
        "함수 정의:": "関数定義:",
        "검증 결과": "検証結果",
        "AST 기반 정적 구조만 확인했습니다. 실제 실행 성공이나 AI 설명의 전체 정확성을 증명하지는 않습니다.": "ASTによる静的構造のみを確認しました。実行の成功やAIの説明全体の正確性を証明するものではありません。",
        "커밋 정보가 없어 특정 버전의 파일 링크는 제공하지 않습니다.": "検証済みのコミットがないため、特定バージョンへのリンクは表示しません。",
        "검증된 GitHub 코드 위치": "検証済みGitHubコード位置",
        "함수 정의": "関数定義",
        "조건문": "条件文",
        "반환문": "return文",
        "링크는 해당 커밋의 소스 위치를 보여주며, 실행 정확성을 보증하지 않습니다.": "リンクは対象コミットのソース位置を示すものであり、実行の正確性を保証しません。",
    },
}


def build_localized_github_report(source_facts, evidence_manifest, language="ko"):
    if language not in SUPPORTED_LANGUAGES:
        raise ValueError("Unsupported report language")

    # The existing presenter validates the facts and source manifest.
    report = build_github_report(source_facts, evidence_manifest)

    if language == "ko":
        return report

    replacements = TRANSLATIONS[language]

    for original, translated in sorted(
        replacements.items(),
        key=lambda pair: len(pair[0]),
        reverse=True,
    ):
        report = report.replace(original, translated)

    if language == "en":
        report = re.sub(r"(\d+)행", r"line \1", report)
    else:
        report = re.sub(r"(\d+)행", r"\1行", report)

    # Do not silently return a partially localized report.
    if re.search(r"[\uac00-\ud7a3]", report):
        raise ValueError("Report contains untranslated Korean text")

    return report


# GITHUB_RESULT_LANGUAGE_V2
def localize_existing_github_report(report, language="ko"):
    if language not in SUPPORTED_LANGUAGES:
        raise ValueError("Unsupported report language")

    if not isinstance(report, str):
        raise TypeError("Report must be text")

    if language == "ko":
        return report

    original_urls = re.findall(
        r"https://github[.]com/[^\s)]+",
        report,
    )

    for before, after in sorted(
        TRANSLATIONS[language].items(),
        key=lambda item: len(item[0]),
        reverse=True,
    ):
        if not before:
            raise ValueError("Empty translation key")
        report = report.replace(before, after)

    # Replace numbered source lines without touching URLs.
    hang = chr(0xD589)
    pattern = re.compile(r"(\d+)" + hang)

    if language == "en":
        report = pattern.sub(
            lambda m: "line " + m.group(1),
            report,
        )
    else:
        report = pattern.sub(
            lambda m: m.group(1) + chr(0x884C),
            report,
        )

    translated_urls = re.findall(
        r"https://github[.]com/[^\s)]+",
        report,
    )

    if translated_urls != original_urls:
        raise ValueError("GitHub source URL was changed")

    if re.search("[\\uac00-\\ud7a3]", report):
        raise ValueError("Untranslated Korean remains")

    return report
