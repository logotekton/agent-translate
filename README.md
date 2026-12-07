<div align="center">

<img src="./assets/logo.svg" width="84" height="84" alt="Agent Translate logo" />

# Agent Translate

**Read your coding agent in your own language, only when it drifts and only when you ask.**

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)
[![Claude Code](https://img.shields.io/badge/Claude%20Code-Dragoman%20mod-d97757)](#dragoman-for-claude-code)
[![Also](https://img.shields.io/badge/Also-Codex%20%7C%20Antigravity-7c3aed)](#live-interpreter-panel-for-codex-and-antigravity)

[한국어](./README.ko.md)

</div>

---

## The problem

You write to your coding agent in your own language, but in a long session it drifts back to English, even with a language setting or a rule in `CLAUDE.md`. Then you have two bad options:

- **Ask the agent to answer again in your language.** That spends a whole turn of your main model and adds noise to the conversation it keeps reading.
- **Paste the reply into a translator.** It doesn't know your project, so "the handler", "that lock" or "drop it to 0.2" come out vague or wrong.

## Dragoman for Claude Code

> *dragoman* (n.): an interpreter who stood beside a diplomat, translating and also explaining what was being asked of them.

Dragoman is a Claude Code mod that puts a small fold under any reply block that isn't in your language. Nothing runs until you open it. When you do, you get a briefing in your language:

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

### Why Dragoman

| | What it means for you |
| :--- | :--- |
| **Only what needs it** | The fold appears only under blocks that aren't in your language, and nothing is translated until you open it. Replies already in your language cost nothing. |
| **A briefing, not just a translation** | A headline, a short summary, the decision the agent is asking you to make, and suggested replies that go straight into the prompt box, followed by the full translation. |
| **Nothing to set up** | No API key, no translation server, no Python. Dragoman uses Claude Code's own model call (Haiku by default). |
| **Your conversation stays untouched** | Translations are drawn on screen only. What the agent reads, and your prompts, stay exactly as they were. |
| **Any language** | Dragoman learns your language from the prompts you type, never from notifications or tool output. Detection is tested on 20 languages, buttons are localized in 10, and any other language works by name. |
| **Code stays code** | Code blocks, inline code, file paths, commands and identifiers are kept as written. |
| **Mac and Windows** | A pure mod with no shell scripts or platform-specific code. |

### Install

From a Claude Code terminal session:

```text
/plugin install dragoman --marketplace logotekton/agent-translate
```

From a shell:

```bash
claude plugin install dragoman --marketplace logotekton/agent-translate
```

In the Claude desktop app, click **+** next to the prompt box, then **Plugins → Add marketplace**, enter `logotekton/agent-translate`, and add **dragoman**.

Then write a prompt in your language. Dragoman learns your language from it, and the next reply in another language gets a fold.

### Settings

| Setting | Default | What it does |
| :--- | :--- | :--- |
| `targetLanguage` | `auto` | The language you read in. `auto` follows the language you type. You can also name one: `Korean`, `日本語`, `es`, or any language name. |
| `model` | `haiku` | The model that writes the briefing: `haiku` or `sonnet`. Sonnet is more careful, slower, and uses more of your Claude usage. |

Change them with `/config` in a terminal session, or under `pluginConfigs.dragoman` in `~/.claude/settings.json`.

### Good to know

- **Usage:** each fold you open makes one call to Claude Code's model, outside your main conversation. It counts toward your Claude usage, a little per open.
- **One fold per block:** a reply split by tool calls can show a fold under each text block.
- **Briefings are kept for the session.** After a restart, opening a fold calls the model again.
- **Windows:** nothing in Dragoman is platform-specific, but so far it has only been run on macOS.

## Live interpreter panel for Codex and Antigravity

This repository also ships the original agent-translate engine: a side panel that watches Claude Code, Codex and Antigravity session logs, and briefs English replies with the files they mention read for context. It currently writes Korean briefings and needs Python 3 on macOS.

```bash
git clone https://github.com/logotekton/agent-translate.git
cd agent-translate
./install.sh
```

- **Antigravity:** in the auxiliary side pane, click **+ → 🌐 실시간 통역**.
- **Claude Code and Codex in a terminal:** run `claude-ko` or `codex-ko` to open the agent with a live interpreter pane beside it, or run `agent-translate panel` in a split you already have. In the panel, `/easy`, `/risk` and `/reply` ask follow-ups, and `/1` or `/2` copies a suggested reply.

It reuses an agent CLI you are already signed in to (`codex`, `agy` or `claude`), so it needs no API key either.

## Roadmap

- Dragoman-style folds for Codex and Antigravity
- Translating the questions Claude asks you (the option picker)
- Keeping briefings across restarts

## Repository layout

| Path | What it is |
| :--- | :--- |
| `dragoman/` | The Dragoman mod for Claude Code: hooks, language detection, tests |
| `core/` | The live interpreter engine: transcript reader, workspace scout, briefing engine, watcher daemon, MCP server, terminal panel |
| `mcp-app/` | The Antigravity side-pane UI |
| `vscode-extension/` | Editor and terminal context-menu extension |
| `install.sh` | Installs the live interpreter panel and its launchers |

## License

[MIT](./LICENSE) © [logotekton](https://github.com/logotekton)
