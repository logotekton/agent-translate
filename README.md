<div align="center">

<img src="./assets/logo.svg" width="84" height="84" alt="oh-english-again logo" />

# oh, English again.

**Your coding agent answered in English again? oh-english-again doesn't stop it. It folds a briefing in your own language under the reply.**

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)
[![Claude Code](https://img.shields.io/badge/Claude%20Code-mod-d97757)](#what-it-does)

[한국어](./README.ko.md)

</div>

---

## The problem

You write to your coding agent in your own language, but in a long session it drifts back to English.

I tried. I set the language option. I wrote "please, answer in Korean" in `CLAUDE.md`. I added a hook that begs again before every prompt. It still answered in English. So I stopped fighting it and decided to accept it: *oh, English again.*

The usual workarounds don't help much either:

- **Ask the agent to answer again in your language.** That spends a whole turn of your main model and adds noise to the conversation it keeps reading.
- **Paste the reply into a translator.** It only sees the text you pasted, not what you asked. You get the sentences in your language, but you still have to work out what the agent wants from you.

## What it does

oh-english-again is a Claude Code mod that puts a small fold under any reply block that isn't in your language. Nothing runs until you open it. When you do, you get a briefing in your language:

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

### Why oh-english-again

| | What it means for you |
| :--- | :--- |
| **Only what needs it** | The fold appears only under blocks that aren't in your language, and nothing is translated until you open it. Replies already in your language cost nothing. |
| **A briefing, not just a translation** | A headline, a short summary, the decision the agent is asking you to make, and suggested replies that go straight into the prompt box, followed by the full translation. |
| **Nothing to set up** | No API key, no translation server, no Python. oh-english-again uses Claude Code's own model call (Haiku by default). |
| **Your conversation stays untouched** | Translations are drawn on screen only. What the agent reads, and your prompts, stay exactly as they were. |
| **Any language** | oh-english-again learns your language from the prompts you type, never from notifications or tool output. Detection is tested on 20 languages, buttons are localized in 10, and any other language works by name. |
| **Code stays code** | Code blocks, inline code, file paths, commands and identifiers are kept as written. |
| **Mac and Windows** | It runs inside Claude Code, so it works wherever Claude Code runs. No scripts, no installers. |

### Getting started

**From the marketplace (recommended).** In a Claude Code terminal session:

```text
/plugin install oh-english-again --marketplace logotekton/oh-english-again
```

Or from a shell:

```bash
claude plugin install oh-english-again --marketplace logotekton/oh-english-again
```

**In the Claude desktop app**, the `/plugin` command doesn't run. Click **+** next to the prompt box, then **Plugins → Add marketplace**, enter `logotekton/oh-english-again`, and add **oh-english-again**. A plugin installed from a terminal for your user also loads in the desktop app.

The mod has no commands or skills of its own, so it may not stand out in plugin lists. To check it is installed, run `claude plugin list` in a terminal, or open a new session and look for the fold under a reply in another language.

**From a clone.** To run a copy you can edit:

1. Clone this repository:

   ```bash
   git clone https://github.com/logotekton/oh-english-again.git
   ```

2. Point Claude Code at the mod folder inside it, `oh-english-again/oh-english-again`:

   - For one terminal session: `claude --plugin-dir ~/oh-english-again/oh-english-again`
   - For every session, the desktop app included: add the folder to the `env` block of `~/.claude/settings.json`.

     ```json
     {
       "env": {
         "CLAUDE_CODE_PLUGIN_DIRS": "/Users/you/oh-english-again/oh-english-again"
       }
     }
     ```

     On Windows, write the path as `C:\\Users\\you\\oh-english-again\\oh-english-again`. If the variable already lists other folders, separate them with `:` on macOS and Linux, or `;` on Windows.

   Use one way or the other: a plugin installed from the marketplace and the same plugin loaded from a folder would load twice.

**Then** open a new session and write a prompt in your language. oh-english-again learns your language from it, and the next reply in another language gets a fold.

**In a session that's already open:**

1. **Load the plugin into it.** Adding the plugin from **+ → Plugins** in the desktop app takes effect right away. If you installed it from a terminal with `claude plugin install`, run `/reload-plugins` in the open session.
2. **If no fold shows up, reopen the session.** Close and reopen it, or in a terminal run `claude --continue`. The conversation carries on, and the plugin loads as the session starts.
3. **Write one prompt in your language.** The mod didn't see the prompts you typed before it loaded, so it learns your language from the next one. After that, replies in another language get a fold, and older replies can get one too as they're drawn again.

### Settings

| Setting | Default | What it does |
| :--- | :--- | :--- |
| `targetLanguage` | `auto` | The language you read in. `auto` follows the language you type. You can also name one: `Korean`, `日本語`, `es`, or any language name. |
| `model` | `haiku` | The model that writes the briefing: `haiku` or `sonnet`. Sonnet is more careful, slower, and uses more of your Claude usage. |

Change them with `/config` in a terminal session, or under `pluginConfigs.oh-english-again` in `~/.claude/settings.json`.

### Good to know

- **Usage:** each fold you open makes one call to Claude Code's model, outside your main conversation. It counts toward your Claude usage, a little per open.
- **One fold per block:** a reply split by tool calls can show a fold under each text block.
- **Briefings are kept for the session.** After a restart, opening a fold calls the model again.
- **Windows:** nothing in oh-english-again is platform-specific, but so far it has only been run on macOS.

## Roadmap

- Translating the questions Claude asks you (the option picker)
- Keeping briefings across restarts

## License

[MIT](./LICENSE) © [logotekton](https://github.com/logotekton)
