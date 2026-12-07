---
name: agent-translate
description: Open or manage the Live Agentic Interpreter side panel for Antigravity, Claude Code, and Codex — zero-drag automatic Korean briefing, codebase-grounded translation, and Sidekick Q&A whenever an agent answers in English.
---

# Agent Translate — Live Agentic Interpreter (`agent-translate`)

Reimagines DeepL as an **autonomous, read-only Sidekick Interpreter Agent** sitting right beside **Antigravity**, **Claude Code**, and **Codex**:

1. **Zero-Drag Real-Time Follow**: Automatically watches active transcripts (`~/.gemini/antigravity/brain`, `~/.claude/projects`, `~/.codex/sessions`). Whenever an agent replies in English, it wakes up automatically (skipping Korean replies).
2. **Codebase-Grounded Translation**: Directly reads referenced files & symbols in the active workspace so vague phrases (`"the handler"`, `"this threshold"`) are translated with exact project context.
3. **Executive Briefing + Interactive Sidekick**: Shows **3-bullet TL;DR**, **Action/Decision Needed**, **1-Click Suggested Replies**, **Full Code-Safe Translation**, and **Mini Sidekick Q&A** (`/easy`, `/risk`, `/reply`, or custom questions) — spending **0 main-session tokens**.

## Opening the Panel

- **In Antigravity**: Call the `open_translator` MCP tool (or tell the user to click **`+` → `🌐 실시간 통역`** in the Auxiliary Side Pane).
- **In Claude Code / Codex Terminal**: Run `claude-ko` / `codex-ko` (auto-splits a right-hand live interpreter pane) or run `agent-translate panel` in any split terminal.
