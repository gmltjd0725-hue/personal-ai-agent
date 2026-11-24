import ast
import html
from pathlib import Path

from app.agent.code_factual_explainer import (
    TARGETS,
    analyze_sources,
    fetch_sources,
    function_node,
)

OUTPUT = Path("data/reports/github_code_step35.html")


def h(value):
    return html.escape(str(value), quote=True)


def function_lines(source, path, name):
    _, node = function_node(source, path, name)
    lines = source.splitlines()
    return [
        (number, lines[number - 1])
        for number in range(node.lineno, node.end_lineno + 1)
    ]


def code_block(lines):
    return "\n".join(
        f"{number:>4}  {text}"
        for number, text in lines
    )


def call_name(node):
    if isinstance(node, ast.Name):
        return node.id

    if isinstance(node, ast.Attribute):
        parent = call_name(node.value)
        return f"{parent}.{node.attr}" if parent else node.attr

    return ""


def expression_summary(node):
    if isinstance(node, ast.Call):
        name = call_name(node.func)
        if name:
            return f"{name}()를 호출한 결과"
    if isinstance(node, ast.Await):
        inner = expression_summary(node.value)
        return f"비동기로 기다린 {inner}"
    return f"`{ast.unparse(node)[:160]}` 값"


def assignment_names(node):
    targets = (
        node.targets if isinstance(node, ast.Assign)
        else [node.target]
    )

    return ", ".join(
        ast.unparse(target)[:100]
        for target in targets
    )


def describe_node(node):
    if isinstance(node, (ast.Assign, ast.AnnAssign)):
        name = assignment_names(node)
        if node.value is None:
            return f"{name} 변수에 타입을 선언합니다."

        return (
            f"{expression_summary(node.value)}을 "
            f"`{name}`에 저장합니다."
        )

    if isinstance(node, ast.If):
        return (
            f"`{ast.unparse(node.test)[:160]}` 조건을 "
            "검사합니다. 조건이 참일 때와 거짓일 때의 "
            "코드는 원본에서 구분해 확인해야 합니다."
        )

    if isinstance(node, ast.Return):
        if node.value is None:
            return "함수를 종료하고 None을 반환합니다."
        return (
            f"{expression_summary(node.value)}을 "
            "호출한 쪽에 반환합니다."
        )

    if isinstance(node, (ast.For, ast.AsyncFor)):
        return (
            f"`{ast.unparse(node.iter)[:120]}`를 "
            "순회하며 반복문 내부의 코드를 실행합니다."
        )

    if isinstance(node, (ast.With, ast.AsyncWith)):
        return "with 문으로 자원을 사용하는 구간입니다."

    if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
        return (
            f"{call_name(node.value.func)}()를 호출합니다. "
            "반환값을 변수에 직접 저장하는 구문은 아닙니다."
        )

    if isinstance(node, ast.Expr) and isinstance(node.value, ast.Await):
        return "비동기 작업이 완료되기를 기다립니다."

    return ""


def explain_function(source, path, name):
    _, func = function_node(source, path, name)
    lines = source.splitlines()
    items = []

    types = (
        ast.Assign,
        ast.AnnAssign,
        ast.If,
        ast.Return,
        ast.For,
        ast.AsyncFor,
        ast.With,
        ast.AsyncWith,
        ast.Expr,
    )

    nodes = sorted(
        (
            n for n in ast.walk(func)
            if isinstance(n, types)
            and hasattr(n, "lineno")
        ),
        key=lambda n: (n.lineno, n.col_offset),
    )

    for node in nodes:
        detail = describe_node(node)
        if not detail:
            continue

        start = node.lineno
        end = getattr(node, "end_lineno", start)

        # 분기문과 루프는 전체 본문을 중복 출력하지 않음.
        if isinstance(node, (
            ast.If, ast.For, ast.AsyncFor,
            ast.With, ast.AsyncWith
        )):
            end = start

        visible_end = min(end, start + 11)
        snippet = code_block([
            (i, lines[i - 1])
            for i in range(start, visible_end + 1)
        ])

        if visible_end < end:
            snippet += "\n     ... (일부 코드 생략)"

        items.append({
            "start": start,
            "end": end,
            "code": snippet,
            "detail": detail,
        })

    return items


def render_original(sources):
    parts = [
        '<section id="original"><h2>01. 전체 원본 코드</h2>',
        '<p>GitHub main 브랜치에서 읽은 분석 대상 함수의 '
        '전체 코드를 줄 번호와 함께 표시합니다.</p>',
    ]

    for path, name in TARGETS.items():
        source = sources[path]
        lines = function_lines(source, path, name)

        parts.append(
            '<article class="panel">'
            f'<h3>{h(name)}() <small>{h(path)}</small></h3>'
            f'<pre><code>{h(code_block(lines))}</code></pre>'
            '</article>'
        )

    parts.append('</section>')
    return "\n".join(parts)


def render_comparison(sources):
    parts = [
        '<section id="comparison">'
        '<h2>02. 원본 코드 ↔ 줄별 상세 설명</h2>',
        '<p>왼쪽은 실제 코드, 오른쪽은 Python AST에서 '
        '확인한 구문과 동작입니다. '
        '함수 호출 결과나 개발 의도는 임의로 만들지 않습니다.</p>',
    ]

    for path, name in TARGETS.items():
        parts.append(
            f'<h3>{h(name)}() <small>{h(path)}</small></h3>'
            '<div class="comparison">'
            '<div class="compare-heading">원본 코드</div>'
            '<div class="compare-heading">코드 설명</div>'
        )

        for item in explain_function(sources[path], path, name):
            parts.append(
                '<div class="code-cell">'
                f'<pre><code>{h(item["code"])}</code></pre>'
                '</div>'
                '<div class="explain-cell">'
                f'<strong>{item["start"]}줄</strong>'
                f'<p>{h(item["detail"])}</p>'
                '</div>'
            )

        parts.append('</div>')

    parts.append('</section>')
    return "\n".join(parts)


def render_connection(analysis):
    relation = analysis["relation"]

    parts = [
        '<section id="connection">'
        '<h2>03. 두 함수가 어떻게 연결되는가?</h2>',
        '<p>처음 보는 사람도 호출하는 쪽과 '
        '호출되는 쪽을 구분할 수 있도록 표시합니다.</p>',
    ]

    if relation:
        parts.append(
            '<div class="flow">'
            '<div class="node">'
            '<strong>① run_agent_with_memory()</strong>'
            f'<small>{h(relation["caller_file"])}'
            f':{relation["call_line"]}</small>'
            '<p>호출하는 함수</p></div>'
            '<div class="arrow">↓ run_agent(user_message) 호출</div>'
            '<div class="node">'
            '<strong>② run_agent()</strong>'
            f'<small>{h(relation["callee_file"])}'
            f':{relation["definition_line"]}</small>'
            '<p>호출되는 함수</p></div>'
            '</div>'
        )

        parts.append(
            '<h3>연결 관계를 순서대로 설명하면</h3>'
            '<ol>'
            '<li><code>run_agent_with_memory()</code> '
            '함수에서 <code>run_agent(user_message)</code>를 호출합니다.</li>'
            '<li><code>user_message</code>를 전달하고, '
            '비동기 처리 결과를 기다립니다.</li>'
            '<li>돌아온 결과는 호출하는 쪽의 '
            '<code>result</code> 변수에 저장됩니다.</li>'
            '<li>이후의 작업 결과 저장 및 반환 과정은 '
            '<code>memory_agent.py</code> 원본에서 확인할 수 있습니다.</li>'
            '</ol>'
        )
    else:
        parts.append(
            '<p>이 두 함수 사이의 직접 호출 관계가 '
            '확인되지 않았습니다.</p>'
        )

    parts.append(
        '<p class="note">이 호출은 특정 조건에 따라 실행될 수 있습니다. '
        '모든 요청에서 실행된다는 뜻은 아닙니다.</p>'
        '</section>'
    )

    return "\n".join(parts)


def build_html(sources):
    analysis = analyze_sources(sources)

    style = """
    * { box-sizing: border-box; }
    body {
        font-family: "Malgun Gothic", "Segoe UI", sans-serif;
        color: #17243a;
        background: #f5f7fb;
        line-height: 1.65;
        margin: 0;
    }
    main { max-width: 1300px; margin: auto; padding: 30px 22px 90px; }
    h1 { font-size: 29px; margin-bottom: 8px; }
    h2 { font-size: 23px; margin-top: 0; }
    h3 { margin-top: 26px; }
    small { font-weight: 400; color: #66758a; display: block; }
    section {
        background: white;
        border: 1px solid #e1e5ee;
        border-radius: 14px;
        padding: 26px;
        margin-top: 25px;
    }
    .panel {
        border: 1px solid #e1e5ee;
        border-radius: 10px;
        padding: 16px;
        margin-top: 16px;
    }
    pre {
        white-space: pre;
        overflow-x: auto;
        font-family: Consolas, monospace;
        font-size: 12px;
        line-height: 1.65;
        margin: 0;
        tab-size: 4;
    }
    .panel pre {
        background: #101b30;
        color: #edf3ff;
        border-radius: 8px;
        padding: 20px;
    }
    .comparison {
        display: grid;
        grid-template-columns: minmax(0, 1.15fr) minmax(0, 1fr);
        border: 1px solid #dfe5ef;
        border-radius: 10px;
        overflow: hidden;
    }
    .compare-heading {
        background: #233653;
        color: white;
        padding: 13px 16px;
        font-weight: 700;
    }
    .code-cell, .explain-cell {
        min-width: 0;
        padding: 13px 16px;
        border-top: 1px solid #e7ebf2;
    }
    .code-cell {
        background: #f3f6fb;
        border-right: 1px solid #dfe5ef;
    }
    .explain-cell p { margin: 6px 0 0; }
    .flow {
        max-width: 620px;
        margin: 24px auto;
        text-align: center;
    }
    .node {
        border: 2px solid #a7bfdc;
        border-radius: 10px;
        padding: 18px;
        background: #f5f9ff;
    }
    .node strong { display: block; font-size: 17px; }
    .arrow { padding: 16px; font-weight: 700; color: #34669d; }
    .note {
        border-left: 3px solid #8498b4;
        padding-left: 14px;
        color: #53657c;
    }
    nav a { margin-right: 18px; color: #1b5a9c; }
    @media (max-width: 760px) {
        .comparison { grid-template-columns: minmax(0, 1fr); }
        .compare-heading { display: none; }
        .code-cell { border-right: 0; }
        .explain-cell { border-bottom: 2px solid #cfd8e5; }
        section { padding: 15px; }
    }
    """

    return (
        '<!DOCTYPE html><html lang="ko"><head>'
        '<meta charset="UTF-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        '<meta http-equiv="Content-Security-Policy" '
        'content="default-src \'none\'; style-src \'unsafe-inline\'">'
        '<title>GitHub 코드 분석 보고서</title>'
        f'<style>{style}</style></head><body><main>'
        '<header>'
        '<h1>GitHub 소스코드 상세 분석 보고서</h1>'
        '<p>원본 코드 · 줄별 설명 · 함수 연결 관계</p>'
        '<p>출처: personal-ai-agent / GitHub main</p>'
        '<nav><a href="#original">전체 원본 코드</a>'
        '<a href="#comparison">코드와 설명 비교</a>'
        '<a href="#connection">함수 연결 구조</a></nav>'
        '</header>'
        + render_original(sources)
        + render_comparison(sources)
        + render_connection(analysis)
        + '<section><h2>04. 분석 범위와 한계</h2>'
        '<p>표시된 코드는 실제 GitHub 조회 결과이며, '
        '설명은 Python AST와 정해진 설명 규칙으로 작성했습니다. '
        '코드의 모든 실행 결과, 네트워크 응답, 개발자의 설계 의도, '
        '동적 호출까지 검증한 것은 아닙니다.</p></section>'
        '</main></body></html>'
    )


def main():
    sources = fetch_sources()
    report = build_html(sources)

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(report, encoding="utf-8")

    print("STATUS: success")
    print("REPORT:", OUTPUT.resolve())
    print("FUNCTIONS:", len(TARGETS))
    print("LAYOUT: ORIGINAL + TWO COLUMNS + CONNECTION")


if __name__ == "__main__":
    main()
