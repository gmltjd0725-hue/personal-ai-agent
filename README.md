<div align="center">

# Personal AI Agent(개발중)

### Local LLM · Intelligent Automation · Evidence-Based Analysis

로컬 LLM과 외부 도구를 활용한 개인용 AI 에이전트

![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![Ollama](https://img.shields.io/badge/Ollama-000000?style=for-the-badge)
![GitHub](https://img.shields.io/badge/GitHub-181717?style=for-the-badge&logo=github)
![Pytest](https://img.shields.io/badge/Pytest-0A9EDC?style=for-the-badge&logo=pytest)
![Status](https://img.shields.io/badge/Status-In_Development-orange?style=for-the-badge)

</div>

---

## Table of Contents

- [Project Overview](#1-project-overview)
- [Tech Stack](#2-tech-stack)
- [System Architecture](#3-system-architecture)
- [Core Features](#4-core-features)
- [Agent Workflow](#5-agent-workflow)
- [GitHub Code Analysis](#6-github-code-analysis)
- [Performance and Testing](#7-performance-and-testing)
- [Security System](#8-security-system)
- [Development Environment](#9-development-environment)
- [Installation](#10-installation)
- [Troubleshooting](#11-troubleshooting)
- [Development Roadmap](#12-development-roadmap)

---

## 1. Project Overview

Personal AI Agent는 사용자의 요청을 분석하고 로컬 LLM과 외부 도구를 활용하여 작업을 수행하는 개인용 AI 에이전트 개발 프로젝트입니다.

단순한 질의응답 시스템을 넘어 작업 판단, 도구 선택, 실행 및 결과 검증이 가능한 에이전트 구축을 목표로 합니다.

### Development Objectives

- 로컬 LLM 기반 자연어 처리
- 사용자 목적에 따른 작업 판단 및 도구 선택
- GitHub 저장소 및 소스코드 분석
- 근거 기반 결과 생성 및 검증
- 사용자 승인 기반 외부 도구 실행
- 반복 작업 자동화 및 자율 개선

## 2. Tech Stack

| Category | Technology | Description |
|---|---|---|
| Language | Python | 에이전트 핵심 로직 |
| Backend | FastAPI | API 서버 및 요청 처리 |
| LLM Runtime | Ollama | 로컬 모델 실행 |
| AI Model | Qwen2.5:1.5B | 자연어 처리 |
| Static Analysis | AST | 소스코드 정적 분석 |
| Integration | GitHub API | 저장소 및 코드 조회 |
| Testing | Pytest | 기능 검증 및 회귀 테스트 |
| Version Control | Git / GitHub | 버전 및 변경 이력 관리 |

## 3. System Architecture

개발 중인 시스템의 개념적 아키텍처입니다.

```mermaid
flowchart TD
    A[User Request] --> B[FastAPI Server]
    B --> C[Request Analysis]
    C --> D{Task Routing}
    D --> E[Local LLM]
    D --> F[GitHub Analysis]
    D --> G[External Tool]
    G --> H{User Approval}
    H -->|Approved| I[Tool Execution]
    H -->|Rejected| J[Stop Execution]
    F --> K[AST Analysis]
    K --> L[Evidence Verification]
    I --> L
    E --> M[Response Processing]
    L --> M
    M --> N[Final Response]

    style A fill:#2563eb,color:#fff
    style D fill:#f59e0b,color:#fff
    style H fill:#f59e0b,color:#fff
    style K fill:#0f766e,color:#fff
    style L fill:#0f766e,color:#fff
    style N fill:#2563eb,color:#fff
```

## 4. Core Features

| Feature | Description | Status |
|---|---|---|
| Local LLM | Ollama 기반 모델 실행 | Implemented |
| GitHub Analysis | 저장소 및 소스코드 분석 | Implemented |
| AST Analysis | Python 정적 분석 | Implemented |
| Approval System | 사용자 승인 기반 도구 접근 | Implemented |
| Web API | FastAPI 기반 요청 처리 | Implemented |
| Multilingual Report | 한국어, 영어, 일본어 보고서 | Partial |
| Autonomous Planning | 목표 기반 작업 계획 | In Development |
| Autoresearch | 자동 실험 및 반복 개선 | Planned |
| Skills System | 재사용 가능한 작업 절차 | Planned |

## 5. Agent Workflow

```mermaid
sequenceDiagram
    participant U as User
    participant A as Agent
    participant T as Tool
    participant V as Verification

    U->>A: Submit Request
    A->>A: Analyze Request
    A->>A: Select Processing Route
    opt Approval Required
        A->>U: Request Approval
        U->>A: Approval Decision
    end
    A->>T: Execute Approved Task
    T-->>A: Return Result
    A->>V: Verify Evidence
    V-->>A: Verification Result
    A-->>U: Final Response
```

## 6. GitHub Code Analysis

모든 코드 분석 요청을 LLM으로 처리하는 대신 AST 기반 정적 분석 경로를 활용하여 불필요한 모델 호출을 줄입니다.

```mermaid
flowchart LR
    A[GitHub Repository]
    --> B[Source Collection]
    --> C[AST Parsing]
    --> D[Code Analysis]
    --> E[Evidence Collection]
    --> F[Analysis Report]
```

### Analysis Objectives

- 클래스 및 함수 구조 분석
- 소스코드 기반 기술 정보 추출
- 분석 근거 및 소스 위치 확인
- 불필요한 LLM 호출 감소
- 응답 처리 시간 개선

## 7. Performance and Testing

### Processing Time

| Processing Route | Execution Time |
|---|---:|
| LLM 활용 처리 경로 | 약 82초 |
| AST 중심 처리 경로 | 약 12초 |
| 처리 시간 차이 | 약 70초 |
| 시간 감소율 | 약 85% |

```text
LLM Pipeline    ████████████████████  82s
Static Analysis ███                   12s
```

> 서로 다른 처리 경로의 개발 중 측정 결과입니다.
> 동일한 응답 품질을 보장하는 통제된 A/B 테스트는 아닙니다.

### Regression Testing

| Metric | Result |
|---|---|
| Framework | Pytest |
| Passed Tests | 143 |
| Manual Approval Test | Excluded |

이전 개발 단계의 측정 결과이며 최신 커밋 기준 재검증이 필요합니다.

## 8. Security System

```mermaid
flowchart TD
    A[Tool Request] --> B{Approval Required}
    B -->|Yes| C[User Confirmation]
    B -->|No| D[Permitted Operation]
    C -->|Approved| D
    C -->|Rejected| E[Execution Blocked]
    D --> F[Execute Task]

    style E fill:#dc2626,color:#fff
    style F fill:#16a34a,color:#fff
```

외부 도구 접근 시 사용자 승인 여부를 확인하여 실행 범위를 관리합니다.

API 인증 정보 관리 및 접근 범위 제한은 지속적으로 보완할 예정입니다.

## 9. Development Environment

| Component | Specification |
|---|---|
| OS | Windows |
| CPU | Intel Core i5-1135G7 |
| RAM | 8 GB |
| GPU | Intel Iris Xe Graphics |
| Terminal | PowerShell |
| LLM | Qwen2.5:1.5B |

제한된 로컬 컴퓨팅 환경에서 실행할 수 있도록 경량 모델과 정적 분석 방식을 활용합니다.

## 10. Installation

### Prerequisites

- Python
- Git
- Ollama
- PowerShell

### Local Model Setup

```powershell
ollama pull qwen2.5:1.5b
ollama list
```

### Virtual Environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

상세 의존성 및 서버 실행 명령어는 소스코드 검증 이후 문서화할 예정입니다.

## 11. Troubleshooting

| Problem | Approach | Result |
|---|---|---|
| 로컬 LLM 처리 지연 | AST 기반 처리 경로 적용 | 처리 시간 감소 |
| 외부 도구 무단 실행 위험 | 사용자 승인 절차 적용 | 실행 범위 제어 |
| 기존 기능 변경 위험 | Pytest 회귀 테스트 | 이전 측정 기준 143개 통과 |
| 다국어 보고서 출력 불일치 | 언어 설정 및 보고서 연동 검증 | 추가 개선 필요 |

## 12. Development Roadmap

### Phase 1 - Core Agent

- [x] 로컬 LLM 연동
- [x] FastAPI 기반 요청 처리
- [x] GitHub 소스코드 분석
- [x] 사용자 승인 시스템
- [x] AST 기반 정적 분석
- [x] 자동 회귀 테스트

### Phase 2 - Advanced Agent

- [ ] 사용자 의도 분석 고도화
- [ ] 목표 기반 자율 작업 계획
- [ ] 다단계 도구 실행
- [ ] 장기 메모리 및 작업 복구
- [ ] 다국어 보고서 안정화
- [ ] Google, GitHub, YouTube 통합 검색
- [ ] 국가별 정보 수집 및 신뢰도 평가

### Phase 3 - Self Improvement

- [ ] Autoresearch System
- [ ] Skills System
- [ ] 기존 결과와 비교
- [ ] 자동 개선안 생성
- [ ] 개선 전후 A/B 테스트
- [ ] 자동 회귀 검사 고도화
- [ ] 개선 실패 시 자동 복구
- [ ] 반복 성능 최적화

---

## Project Status

> Work in Progress

현재 핵심 기능을 구현하고 시스템 안정성 및 자율 작업 수행 능력을 개선하고 있는 개인 개발 프로젝트입니다.

---

<div align="center">

### Developer

[![GitHub](https://img.shields.io/badge/GitHub-gmltjd0725--hue-181717?style=for-the-badge&logo=github)](https://github.com/gmltjd0725-hue)

Personal AI Agent Development Project

</div>
