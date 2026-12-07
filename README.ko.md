<div align="center">

<img src="./assets/logo.svg" width="84" height="84" alt="oh-english-again 로고" />

# oh, English again.

**코딩 에이전트가 또 영어로 답했나요? oh-english-again은 그걸 막지 않아요. 대신 그 답변 밑에 모국어 브리핑을 접어서 붙여줘요.**

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)
[![Claude Code](https://img.shields.io/badge/Claude%20Code-mod-d97757)](#무엇을-하나요)

[English](./README.md)

</div>

---

## 이런 문제가 있었어요

코딩 에이전트에게 한국어로 말해도, 세션이 길어지면 어느 순간 영어로 답해요.

해볼 건 다 해봤어요. 언어 설정도 바꾸고, `CLAUDE.md`에 "제발 한국어로 답해줘"라고 적고, 프롬프트마다 다시 부탁하는 훅까지 걸었어요. 그래도 영어로 답하더라고요. 그래서 싸우는 건 그만두고 인정하고 받아들이기로 했어요. *아, 또 영어네.*

흔한 해결책도 아쉽긴 마찬가지예요.

- **"한국어로 다시 답해줘"라고 하기**: 메인 모델이 한 턴을 통째로 다시 써요. 다시 받은 답도 대화 기록에 쌓여서 에이전트가 계속 읽게 돼요.
- **번역기에 붙여넣기**: 번역기는 붙여넣은 글만 봐요. 내가 뭘 물었는지는 모르니, 문장은 한국어로 바뀌어도 에이전트가 나한테 뭘 원하는지는 결국 내가 알아내야 해요.

## 무엇을 하나요

oh-english-again은 Claude Code 모드예요. 내 언어가 아닌 답변 밑에 작은 접힘 버튼을 붙여요. 펼치기 전에는 아무것도 실행하지 않아요. 펼치면 내 언어로 브리핑을 보여줘요.

```text
● I moved the retry logic into `api/client.ts` and the tests pass. Should I also
  add a timeout test for the upload endpoint before we tag v1.4.0?

  ▸ 🌐 한국어로 보기
```

```text
  ▾ 🌐 접기
    재시도 로직 이동과 테스트 추가 여부

    요약
    - 재시도 로직을 `api/client.ts`로 옮겼고 테스트는 통과
    - v1.4.0 태그 전에 업로드 시간 초과 테스트를 추가할지 묻는 중

    내가 정할 것: 업로드 시간 초과 테스트를 지금 추가할지

    전체 통역
    재시도 로직을 `api/client.ts`로 옮겼고 테스트도 통과해요.
    `v1.4.0` 태그를 달기 전에 업로드 엔드포인트의 시간 초과 테스트도 추가할까요?

    추천 답장 (누르면 입력창에 들어가요)
    [ 1. 테스트 추가 ]  [ 2. 태그 먼저 ]
```

### oh-english-again의 장점

| | 무슨 뜻이냐면 |
| :--- | :--- |
| **필요한 것만** | 내 언어가 아닌 답변에만 버튼이 붙고, 펼칠 때만 번역해요. 이미 내 언어로 온 답변에는 비용이 들지 않아요. |
| **번역이 아니라 브리핑** | 한 줄 제목, 짧은 요약, 에이전트가 나에게 정해달라는 것, 누르면 입력창에 들어가는 추천 답장, 그리고 전체 번역까지 보여줘요. |
| **설치할 게 없음** | API 키도, 번역 서버도, Python도 필요 없어요. Claude Code에 내장된 모델 호출(기본 Haiku)을 써요. |
| **대화는 그대로** | 번역은 화면에만 그려요. 에이전트가 읽는 내용과 내 프롬프트는 바뀌지 않아요. |
| **어떤 언어든** | 내가 직접 친 프롬프트에서 내 언어를 알아내요. 알림이나 도구 출력은 근거로 쓰지 않아요. 언어 감지는 20개 언어로 테스트했고, 버튼 문구는 10개 언어로 준비했어요. 그 밖의 언어도 이름만 적으면 그 언어로 통역해요. |
| **코드는 코드대로** | 코드 블록, 인라인 코드, 파일 경로, 명령어, 식별자는 원문 그대로 둬요. |
| **맥과 윈도우** | Claude Code 안에서 돌아가서 Claude Code가 되는 곳이면 어디서든 돼요. 스크립트도 설치 프로그램도 없어요. |

### 시작하기

**마켓플레이스로 설치 (추천).** Claude Code 터미널 세션에서:

```text
/plugin install oh-english-again --marketplace logotekton/oh-english-again
```

셸에서는:

```bash
claude plugin install oh-english-again --marketplace logotekton/oh-english-again
```

**Claude 데스크톱 앱에서는** `/plugin` 명령이 동작하지 않아요. 입력창 옆 **+** → **Plugins → Add marketplace**에 `logotekton/oh-english-again`을 넣고 **oh-english-again**을 추가하면 돼요. 터미널에서 내 계정용으로 설치하면 데스크톱 앱에서도 같이 불러와요.

이 모드는 자체 명령이나 스킬이 없어서 플러그인 목록에서 눈에 잘 안 띌 수 있어요. 설치됐는지는 터미널에서 `claude plugin list`로 보거나, 새 세션에서 다른 언어 답변 밑에 버튼이 붙는지로 확인하면 돼요.

**레포를 받아서 쓰기.** 직접 고쳐 쓰고 싶을 때:

1. 이 레포를 받아요.

   ```bash
   git clone https://github.com/logotekton/oh-english-again.git
   ```

2. 그 안의 모드 폴더 `oh-english-again/oh-english-again`을 Claude Code에 연결해요.

   - 터미널 세션 하나에서만: `claude --plugin-dir ~/oh-english-again/oh-english-again`
   - 모든 세션에서 (데스크톱 앱 포함): `~/.claude/settings.json`의 `env`에 폴더 경로를 적어요.

     ```json
     {
       "env": {
         "CLAUDE_CODE_PLUGIN_DIRS": "/Users/you/oh-english-again/oh-english-again"
       }
     }
     ```

     윈도우에서는 `C:\\Users\\you\\oh-english-again\\oh-english-again`처럼 적어요. 이미 다른 폴더가 적혀 있으면 맥과 리눅스는 `:`, 윈도우는 `;`로 구분해서 이어 붙여요.

   두 방법 중 하나만 쓰세요. 마켓플레이스로 설치한 것과 폴더로 연결한 것이 둘 다 있으면 같은 모드가 두 번 불러와져요.

**그다음** 새 세션을 열고 내 언어로 프롬프트를 하나 쳐요. oh-english-again이 그걸 보고 내 언어를 알아내고, 그다음부터 다른 언어로 온 답변에 버튼이 붙어요.

**이미 열려 있는 세션에서 쓰려면:**

1. **그 세션에 플러그인 불러오기.** 데스크톱 앱의 **+ → Plugins**로 추가했다면 바로 적용돼요. 터미널에서 `claude plugin install`로 설치했다면, 열려 있는 세션에서 `/reload-plugins`를 실행해요.
2. **버튼이 안 보이면 세션 다시 열기.** 세션을 닫았다가 다시 열거나, 터미널이라면 `claude --continue`로 이어서 시작해요. 대화는 그대로 이어지고, 세션이 시작될 때 플러그인을 불러와요.
3. **내 언어로 프롬프트 하나 치기.** 모드가 붙기 전에 친 프롬프트는 모드가 보지 못했어요. 그래서 다음 프롬프트에서 내 언어를 배워요. 그 뒤로는 다른 언어로 온 답변에 버튼이 붙고, 다시 그려지는 예전 답변에도 붙을 수 있어요.

### 설정

| 설정 | 기본값 | 하는 일 |
| :--- | :--- | :--- |
| `targetLanguage` | `auto` | 읽을 언어예요. `auto`면 내가 치는 언어를 따라가요. `Korean`, `日本語`, `es`처럼 직접 정할 수도 있고, 목록에 없는 언어도 이름을 적으면 돼요. |
| `model` | `haiku` | 브리핑을 만드는 모델이에요. `haiku`와 `sonnet` 중에서 골라요. `sonnet`이 더 꼼꼼하지만 느리고 Claude 사용량도 더 들어요. |

터미널 세션에서는 `/config`로 바꾸고, 아니면 `~/.claude/settings.json`의 `pluginConfigs.oh-english-again` 아래에 적으면 돼요.

### 알아두면 좋은 것

- **사용량**: 버튼을 하나 펼칠 때마다 메인 대화 밖에서 Claude Code 모델을 한 번 불러요. 조금씩 Claude 사용량에 포함돼요.
- **버튼 개수**: 한 답변이 도구 실행으로 나뉘면 글 조각마다 버튼이 붙을 수 있어요.
- **브리핑 보관**: 브리핑은 세션 동안만 기억해요. 재시작한 뒤에 다시 펼치면 모델을 다시 불러요.
- **윈도우**: OS별 코드는 없지만, 지금까지는 macOS에서만 실행해 봤어요.

## 앞으로 할 일

- Claude가 선택지를 내밀며 묻는 질문 창 번역하기
- 재시작해도 브리핑 기억하기

## 라이선스

[MIT](./LICENSE) © [logotekton](https://github.com/logotekton)
