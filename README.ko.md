<div align="center">

<img src="./assets/logo.svg" width="84" height="84" alt="Agent Translate 로고" />

# Agent Translate

**코딩 에이전트가 영어로 튀었을 때, 필요한 답변만 내 언어로 읽기**

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)
[![Claude Code](https://img.shields.io/badge/Claude%20Code-Dragoman%20mod-d97757)](#claude-code용-dragoman)
[![Also](https://img.shields.io/badge/Also-Codex%20%7C%20Antigravity-7c3aed)](#codex와-antigravity용-실시간-통역-패널)

[English](./README.md)

</div>

---

## 이런 문제가 있었어요

코딩 에이전트에게 한국어로 말해도, 세션이 길어지면 어느 순간 영어로 답해요. 언어 설정을 하거나 `CLAUDE.md`에 규칙을 적어둬도 마찬가지예요. 그럴 때 할 수 있는 건 둘 다 아쉬워요.

- **"한국어로 다시 답해줘"라고 하기**: 메인 모델이 한 턴을 통째로 다시 써요. 다시 받은 답도 대화 기록에 쌓여서 에이전트가 계속 읽게 돼요.
- **번역기에 붙여넣기**: 번역기는 내 프로젝트를 몰라요. "the handler", "that lock", "drop it to 0.2" 같은 말이 엉뚱하게 번역돼요.

## Claude Code용 Dragoman

> *dragoman(드래고먼)*: 외교관 옆에서 말을 옮겨주고, 상대가 무엇을 요구하는지까지 풀어주던 통역관

Dragoman은 Claude Code 모드예요. 내 언어가 아닌 답변 밑에 작은 접힘 버튼을 붙여요. 펼치기 전에는 아무것도 실행하지 않아요. 펼치면 내 언어로 브리핑을 보여줘요.

```text
● I refactored the session parser so it skips Korean replies. Should I also add a
  pytest for the Codex transcript format before we tag v0.2.1?

  ▸ 🌐 한국어로 보기
```

```text
  ▾ 🌐 접기
    세션 파서 수정과 테스트 추가 여부

    요약
    - 세션 파서가 한국어 답변을 건너뛰도록 바꿈
    - v0.2.1 태그 전에 Codex 기록 형식 테스트를 추가할지 묻는 중

    내가 정할 것: Codex 기록 형식 pytest를 지금 추가할지

    전체 통역
    세션 파서를 리팩터링해서 한국어 답변은 건너뛰도록 했어요.
    `v0.2.1` 태그를 달기 전에 Codex 기록 형식 pytest도 추가할까요?

    추천 답장 (누르면 입력창에 들어가요)
    [ 1. 테스트 추가 ]  [ 2. 태그 먼저 ]
```

### Dragoman의 장점

| | 무슨 뜻이냐면 |
| :--- | :--- |
| **필요한 것만** | 내 언어가 아닌 답변에만 버튼이 붙고, 펼칠 때만 번역해요. 이미 내 언어로 온 답변에는 비용이 들지 않아요. |
| **번역이 아니라 브리핑** | 한 줄 제목, 짧은 요약, 에이전트가 나에게 정해달라는 것, 누르면 입력창에 들어가는 추천 답장, 그리고 전체 번역까지 보여줘요. |
| **설치할 게 없음** | API 키도, 번역 서버도, Python도 필요 없어요. Claude Code에 내장된 모델 호출(기본 Haiku)을 써요. |
| **대화는 그대로** | 번역은 화면에만 그려요. 에이전트가 읽는 내용과 내 프롬프트는 바뀌지 않아요. |
| **어떤 언어든** | 내가 직접 친 프롬프트에서 내 언어를 알아내요. 알림이나 도구 출력은 근거로 쓰지 않아요. 언어 감지는 20개 언어로 테스트했고, 버튼 문구는 10개 언어로 준비했어요. 그 밖의 언어도 이름만 적으면 그 언어로 통역해요. |
| **코드는 코드대로** | 코드 블록, 인라인 코드, 파일 경로, 명령어, 식별자는 원문 그대로 둬요. |
| **맥과 윈도우** | 셸 스크립트나 OS별 코드가 없는 순수 모드예요. |

### 설치

Claude Code 터미널 세션에서:

```text
/plugin install dragoman --marketplace logotekton/agent-translate
```

셸에서:

```bash
claude plugin install dragoman --marketplace logotekton/agent-translate
```

Claude 데스크톱 앱에서는 입력창 옆 **+** → **Plugins → Add marketplace**에 `logotekton/agent-translate`를 넣고 **dragoman**을 추가하면 돼요.

설치한 뒤 내 언어로 프롬프트를 하나 쳐 주세요. Dragoman이 그걸 보고 내 언어를 알아내고, 그다음부터 다른 언어로 온 답변에 버튼이 붙어요.

### 설정

| 설정 | 기본값 | 하는 일 |
| :--- | :--- | :--- |
| `targetLanguage` | `auto` | 읽을 언어예요. `auto`면 내가 치는 언어를 따라가요. `Korean`, `日本語`, `es`처럼 직접 정할 수도 있고, 목록에 없는 언어도 이름을 적으면 돼요. |
| `model` | `haiku` | 브리핑을 만드는 모델이에요. `haiku`와 `sonnet` 중에서 골라요. `sonnet`이 더 꼼꼼하지만 느리고 Claude 사용량도 더 들어요. |

터미널 세션에서는 `/config`로 바꾸고, 아니면 `~/.claude/settings.json`의 `pluginConfigs.dragoman` 아래에 적으면 돼요.

### 알아두면 좋은 것

- **사용량**: 버튼을 하나 펼칠 때마다 메인 대화 밖에서 Claude Code 모델을 한 번 불러요. 조금씩 Claude 사용량에 포함돼요.
- **버튼 개수**: 한 답변이 도구 실행으로 나뉘면 글 조각마다 버튼이 붙을 수 있어요.
- **브리핑 보관**: 브리핑은 세션 동안만 기억해요. 재시작한 뒤에 다시 펼치면 모델을 다시 불러요.
- **윈도우**: OS별 코드는 없지만, 지금까지는 macOS에서만 실행해 봤어요.

## Codex와 Antigravity용 실시간 통역 패널

이 레포에는 원래의 agent-translate 엔진도 들어 있어요. Claude Code, Codex, Antigravity의 세션 기록을 지켜보다가 영어 답변이 오면, 답변에 나온 파일을 직접 열어본 뒤 옆 패널에 브리핑해요. 지금은 한국어 브리핑만 만들고, macOS에서 Python 3가 필요해요.

```bash
git clone https://github.com/logotekton/agent-translate.git
cd agent-translate
./install.sh
```

- **Antigravity**: 오른쪽 보조 패널에서 **+ → 🌐 실시간 통역**을 눌러요.
- **터미널의 Claude Code와 Codex**: `claude-ko`나 `codex-ko`로 실행하면 에이전트 옆에 통역 패널이 함께 열려요. 이미 열어둔 분할 창에서는 `agent-translate panel`을 실행하면 돼요. 패널에서는 `/easy`, `/risk`, `/reply`로 이어서 묻고, `/1`, `/2`로 추천 답장을 복사해요.

이미 로그인해 둔 에이전트 CLI(`codex`, `agy`, `claude`)를 불러 쓰기 때문에, 이쪽도 API 키가 필요 없어요.

## 앞으로 할 일

- Codex와 Antigravity에도 Dragoman 방식의 접힘 버튼 붙이기
- Claude가 선택지를 내밀며 묻는 질문 창 번역하기
- 재시작해도 브리핑 기억하기

## 레포 구성

| 경로 | 내용 |
| :--- | :--- |
| `dragoman/` | Claude Code용 Dragoman 모드: 훅, 언어 감지, 테스트 |
| `core/` | 실시간 통역 엔진: 세션 기록 읽기, 작업 폴더 탐색, 브리핑 엔진, 감시 데몬, MCP 서버, 터미널 패널 |
| `mcp-app/` | Antigravity 보조 패널 화면 |
| `vscode-extension/` | 에디터·터미널 우클릭 메뉴 확장 |
| `install.sh` | 실시간 통역 패널과 실행 명령 설치 |

## 라이선스

[MIT](./LICENSE) © [logotekton](https://github.com/logotekton)
