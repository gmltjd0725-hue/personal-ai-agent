# STEP 41-B — 실행 구조·데이터 흐름·예외 분석

GitHub commit: `4544dc4dbbd7096b131dbfb88981969a5418b576`

**주의:** 이 보고서는 정적 구문 분석입니다. 실제 실행 경로를 재현하는 완전한 CFG나 값의 출처를 증명하는 데이터 흐름 분석은 아닙니다.

## run_agent()

- 파일: `app/agent/core.py`
- 정의: 70~143줄
- try 구문: 0개
- 명시적 raise 구문: 0개

### 실행 구조 및 조건별 코드

**71줄 — assignment**

- 대입 대상: `messages`
- 값 표현식: `[{'role': 'system', 'content': 'You are a helpful AI agent. For arithmetic requests, call the calculator tool. Never invent tool results. Answer the user in Korean.'}, {'role': 'user', 'content': user_message}]`

**84줄 — resource_scope**

- 구문: `AsyncWith`

**85줄 — assignment**

- 대입 대상: `response`
- 값 표현식: `await client.post(OLLAMA_URL, json={'model': MODEL_NAME, 'messages': messages, 'tools': TOOL_SCHEMA, 'options': {'temperature': 0}, 'stream': False})`

**95줄 — expression**

- 구문: `response.raise_for_status()`

**96줄 — assignment**

- 대입 대상: `assistant_message`
- 값 표현식: `response.json()['message']`

**98줄 — assignment**

- 대입 대상: `tool_calls`
- 값 표현식: `assistant_message.get('tool_calls', [])`

**100줄 — condition**

- 조건: `not tool_calls`

**101줄 — return**

- 반환 표현식: `{'response': assistant_message.get('content', ''), 'tool_used': None, 'tool_result': None}`
- 소속 분기: `[{"line": 100, "condition": "not tool_calls", "branch": "true"}]`

**107줄 — expression**

- 구문: `messages.append(assistant_message)`

**108줄 — assignment**

- 대입 대상: `executed`
- 값 표현식: `[]`

**110줄 — loop**

- 구문: `tool_calls`

**111줄 — assignment**

- 대입 대상: `function`
- 값 표현식: `call['function']`
- 소속 분기: `[{"line": 110, "condition": "tool_calls", "branch": "loop_body"}]`

**112줄 — assignment**

- 대입 대상: `name`
- 값 표현식: `function['name']`
- 소속 분기: `[{"line": 110, "condition": "tool_calls", "branch": "loop_body"}]`

**113줄 — assignment**

- 대입 대상: `arguments`
- 값 표현식: `function['arguments']`
- 소속 분기: `[{"line": 110, "condition": "tool_calls", "branch": "loop_body"}]`

**115줄 — condition**

- 조건: `isinstance(arguments, str)`
- 소속 분기: `[{"line": 110, "condition": "tool_calls", "branch": "loop_body"}]`

**116줄 — assignment**

- 대입 대상: `arguments`
- 값 표현식: `json.loads(arguments)`
- 소속 분기: `[{"line": 110, "condition": "tool_calls", "branch": "loop_body"}, {"line": 115, "condition": "isinstance(arguments, str)", "branch": "true"}]`

**118줄 — assignment**

- 대입 대상: `result`
- 값 표현식: `execute_tool(name, **arguments)`
- 소속 분기: `[{"line": 110, "condition": "tool_calls", "branch": "loop_body"}]`

**119줄 — expression**

- 구문: `executed.append({'name': name, 'result': result})`
- 소속 분기: `[{"line": 110, "condition": "tool_calls", "branch": "loop_body"}]`

**121줄 — expression**

- 구문: `messages.append({'role': 'tool', 'tool_name': name, 'content': str(result)})`
- 소속 분기: `[{"line": 110, "condition": "tool_calls", "branch": "loop_body"}]`

**127줄 — assignment**

- 대입 대상: `response`
- 값 표현식: `await client.post(OLLAMA_URL, json={'model': MODEL_NAME, 'messages': messages, 'options': {'temperature': 0}, 'stream': False})`

**136줄 — expression**

- 구문: `response.raise_for_status()`

**137줄 — assignment**

- 대입 대상: `final_message`
- 값 표현식: `response.json()['message']`

**139줄 — return**

- 반환 표현식: `{'response': final_message.get('content', ''), 'tool_used': executed[0]['name'], 'tool_result': executed[0]['result']}`

### 변수의 대입·참조 위치

| 변수 | 대입 줄 | 참조 줄 |
|---|---|---|
| `MODEL_NAME` | - | 85, 127 |
| `OLLAMA_URL` | - | 85, 127 |
| `TOOL_SCHEMA` | - | 85 |
| `arguments` | 113, 116 | 115, 116, 118 |
| `assistant_message` | 96 | 98, 101 |
| `call` | - | 111 |
| `client` | - | 85, 127 |
| `execute_tool` | - | 118 |
| `executed` | 108 | 139 |
| `final_message` | 137 | 139 |
| `function` | 111 | 112, 113 |
| `isinstance` | - | 115 |
| `json` | - | 116 |
| `messages` | 71 | 85, 127 |
| `name` | 112 | 118 |
| `response` | 85, 127 | 96, 137 |
| `result` | 118 | - |
| `str` | - | 115 |
| `tool_calls` | 98 | 100 |
| `user_message` | - | 71 |

참고: 일부 구조의 변수 참조는 수집 범위에 포함되지 않을 수 있습니다.

## run_agent_with_memory()

- 파일: `app/agent/memory_agent.py`
- 정의: 14~78줄
- try 구문: 0개
- 명시적 raise 구문: 0개

### 실행 구조 및 조건별 코드

**15줄 — assignment**

- 대입 대상: `history`
- 값 표현식: `get_recent_tasks(limit=5)`

**17줄 — condition**

- 조건: `history`

**18줄 — assignment**

- 대입 대상: `history_text`
- 값 표현식: `'\n'.join((f"User: {item['user_message']}\nAgent: {item['agent_response']}" for item in reversed(history)))`
- 소속 분기: `[{"line": 17, "condition": "history", "branch": "true"}]`

**24줄 — assignment**

- 대입 대상: `history_text`
- 값 표현식: `'No previous tasks.'`
- 소속 분기: `[{"line": 17, "condition": "history", "branch": "false"}]`

**26줄 — assignment**

- 대입 대상: `memory_request`
- 값 표현식: `f"Answer the user's question using previous task records when relevant. Do not invent missing history. Respond in Korean.\n\nPrevious tasks:\n{history_text}\n\nCurrent user question:\n{user_message}"`

**35줄 — assignment**

- 대입 대상: `memory_keywords`
- 값 표현식: `('previous', 'before', 'last time', 'remember', '이전', '지난', '기억', '과거')`

**40줄 — assignment**

- 대입 대상: `is_memory_question`
- 값 표현식: `any((keyword in user_message.lower() for keyword in memory_keywords))`

**45줄 — condition**

- 조건: `is_memory_question`

**46줄 — resource_scope**

- 구문: `AsyncWith`
- 소속 분기: `[{"line": 45, "condition": "is_memory_question", "branch": "true"}]`

**47줄 — assignment**

- 대입 대상: `response`
- 값 표현식: `await client.post(OLLAMA_URL, json={'model': MODEL_NAME, 'messages': [{'role': 'user', 'content': memory_request}], 'stream': False})`
- 소속 분기: `[{"line": 45, "condition": "is_memory_question", "branch": "true"}]`

**57줄 — expression**

- 구문: `response.raise_for_status()`
- 소속 분기: `[{"line": 45, "condition": "is_memory_question", "branch": "true"}]`

**58줄 — assignment**

- 대입 대상: `answer`
- 값 표현식: `response.json()['message']['content']`
- 소속 분기: `[{"line": 45, "condition": "is_memory_question", "branch": "true"}]`

**60줄 — assignment**

- 대입 대상: `result`
- 값 표현식: `{'response': answer, 'tool_used': None, 'tool_result': None}`
- 소속 분기: `[{"line": 45, "condition": "is_memory_question", "branch": "true"}]`

**66줄 — assignment**

- 대입 대상: `result`
- 값 표현식: `await run_agent(user_message)`
- 소속 분기: `[{"line": 45, "condition": "is_memory_question", "branch": "false"}]`

**68줄 — assignment**

- 대입 대상: `task_id`
- 값 표현식: `save_task(user_message=user_message, agent_response=result['response'], tool_used=result['tool_used'], tool_result=str(result['tool_result']) if result['tool_result'] is not None else None)`

**78줄 — return**

- 반환 표현식: `{**result, 'task_id': task_id}`

### 변수의 대입·참조 위치

| 변수 | 대입 줄 | 참조 줄 |
|---|---|---|
| `MODEL_NAME` | - | 47 |
| `OLLAMA_URL` | - | 47 |
| `answer` | 58 | 60 |
| `any` | - | 40 |
| `client` | - | 47 |
| `get_recent_tasks` | - | 15 |
| `history` | 15 | 17, 18 |
| `history_text` | 18, 24 | 26 |
| `is_memory_question` | 40 | 45 |
| `item` | - | 18 |
| `keyword` | - | 40 |
| `memory_keywords` | 35 | 40 |
| `memory_request` | 26 | 47 |
| `response` | 47 | 58 |
| `result` | 60, 66 | 68, 78 |
| `reversed` | - | 18 |
| `run_agent` | - | 66 |
| `save_task` | - | 68 |
| `str` | - | 68 |
| `task_id` | 68 | 78 |
| `user_message` | - | 26, 40, 66, 68 |

참고: 일부 구조의 변수 참조는 수집 범위에 포함되지 않을 수 있습니다.
