<div align="center">

<img src="./assets/logo.svg" width="84" height="84" alt="Agent Translate Logo" />

# Agent Translate

**DeepL, Reimagined as an Autonomous Coding-Agent Sidekick**

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)
[![Agents](https://img.shields.io/badge/Works%20With-Claude%20Code%20%7C%20Antigravity%20%7C%20Codex-7c3aed)](#install--run-10-seconds)
[![Main Session Tokens](https://img.shields.io/badge/Main%20Session%20Tokens-0-10b981)](#what-makes-it-agentic)

[한국어 문서 (Korean Guide)](./README.ko.md)

</div>

---

## The Problem

When coding sessions grow long (50k–200k tokens), AI coding agents (**Claude Code**, **Google Antigravity**, **OpenAI Codex**) inevitably drift back into replying in English — even when you enforce `CLAUDE.md`, `GEMINI.md`, `AGENTS.md`, or post-turn hooks.

1. **Typing *"Reply in Korean / Japanese / Spanish"* inside your main session burns massive tokens** — re-sending a 150k-token Opus / Pro / GPT trajectory just to translate two paragraphs.
2. **Classic translators (Google Translate / static DeepL) are blind to your repository** — they mistranslate developer jargon (`race condition` → *"horse race condition"*) and have zero idea what *"the handler"*, *"that lock"*, or *"lowering it to 0.20"* refers to in your actual codebase.

---

## What Makes Agent Translate *Agentic*?

**Agent Translate** places a live **Sidekick Interpreter Panel** right beside your coding agent:

```mermaid
flowchart LR
  A["Claude Code / Antigravity / Codex<br/>Session JSONL Logs"] -->|"Tail-only live watch<br/>(skips non-English turns)"| B["Language & Code Filter"]
  B --> C["Workspace Context Scout<br/>(Reads referenced files & symbols)"]
  C --> D["Read-Only Sidekick Agent<br/>(Codex / Hydrogen / Haiku / Gemini Flash-Lite)"]
  D --> E["Live Side Panel<br/>⚡ 3-Bullet TL;DR<br/>🎯 Decision Radar + 1-Click Reply<br/>📖 Codebase-Grounded Translation<br/>💬 Interactive Sidekick Q&A"]
```

- **🛰️ Zero-Drag Real-Time Auto-Follow**: Watches active local transcripts (`~/.claude/projects`, `~/.gemini/antigravity/brain`, `~/.codex/sessions`). Automatically strips code blocks before computing prose language ratios so native-language answers containing large code blocks are never falsely triggered.
- **🔍 Autonomous Codebase & Session Grounding**: Before translating, the Sidekick inspects your preceding prompt and **reads the actual files & line ranges referenced in the English reply** (e.g. `📂 core/session_context.py (L66-L97)`) so ambiguous pronouns and architectural references are grounded in your real code.
- **⚡ Executive Briefing + Decision Radar**:
  - **Headline & 3-Bullet TL;DR** for 2-second scanning
  - **Decision Radar** (`🟢 No Action` / `🟡 Choice Needed` / `🟠 Approval Needed` / `🔴 Warning`) + **1-Click Suggested Replies** (`📨 Send` directly to chat or `📋 Copy`)
  - **100% Code-Safe Full Translation** + **Code Context Notes**
- **💬 Interactive Mini Sidekick Q&A**: Click `[🍼 Explain Simply]`, `[⚠️ Check Risks]`, or ask any follow-up question (*"Will changing that function break other callers?"*) right inside the side panel — answered by the read-only Sidekick **without touching or polluting your main coding session**.
- **🔑 Zero Separate API Keys Needed**: Out-of-the-box, reuses your already-authenticated local CLI (`codex exec --ephemeral -s read-only`, `agy` Hydrogen Low, or `claude --model haiku`), with optional `gemini-2.5-flash-lite` API support for sub-second speed.

---

## Install & Run (10 Seconds)

```bash
git clone https://github.com/logotekton/agent-translate.git
cd agent-translate
./install.sh
```

### 1. Google Antigravity (`Antigravity.app`)
Open the Auxiliary Side Pane **`+` → `🌐 실시간 통역`** (or ask *"Open the live interpreter panel"*). English replies automatically stream into the side panel as cards with 1-click reply buttons.

### 2. Claude Code & OpenAI Codex (Terminal Split Pane)
Launch with an automatic right-hand live interpreter split pane (`tmux`, `iTerm2`, `Terminal`, `Ghostty`):
```bash
claude-ko   # Opens claude on the left + Live Interpreter Panel on the right
codex-ko    # Opens codex on the left + Live Interpreter Panel on the right
```
Or attach to any already-running session in a split terminal (`⌘D`):
```bash
agent-translate panel
```
Inside the terminal panel, use `/easy`, `/risk`, `/reply`, `/1` or `/2` (copy suggested reply), `/now`, or type any free-form question!

### 3. VS Code / Antigravity IDE / Cursor
Select any English output in the Editor or Integrated Terminal → **Right-Click → `🌐 한국어로 맥락 번역 (Agent Translate)`** (or `⌥⇧T`).

---

## Architecture & Repository Structure

| Path | Purpose |
| :--- | :--- |
| `core/session_context.py` | Tail-only JSONL transcript reader across Claude Code, Antigravity, and Codex + code-stripped prose language detector |
| `core/workspace_scout.py` | Autonomous read-only file, line-range, and symbol resolver inside the active repository |
| `core/agentic_engine.py` | Structured Agentic Briefing & Sidekick Q&A engine across Codex, Antigravity Hydrogen, Claude Haiku, and Gemini Flash-Lite |
| `core/live_daemon.py` | Lock-guarded real-time watcher with debounced turn-stability checks |
| `core/mcp_server.py` | Zero-dependency `SEP-1865` MCP App server for Antigravity, Claude Code, and Codex |
| `core/tui_panel.py` | Interactive split-pane terminal TUI panel (`claude-ko`, `codex-ko`, `agent-translate panel`) |
| `mcp-app/` | Single-file bundled `@modelcontextprotocol/ext-apps` UI for Antigravity's Side Pane |
| `vscode-extension/` | Editor & Integrated Terminal context-menu extension |

## License

[MIT](./LICENSE) © [logotekton](https://github.com/logotekton)
