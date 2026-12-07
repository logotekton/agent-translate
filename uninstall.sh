#!/usr/bin/env bash
set -euo pipefail

echo "🧹 Uninstalling Agent Translate..."
pkill -f "AgentTranslate.app/Contents/MacOS/AgentTranslate" 2>/dev/null || true
rm -rf "$HOME/Library/Services/AgentTranslate.app"
/System/Library/CoreServices/pbs -update 2>/dev/null || true

rm -f "$HOME/.local/bin/agent-translate"
rm -rf "$HOME/.gemini/config/plugins/agent-translate"
rm -f "$HOME/.claude/skills/agent-translate"
rm -f "$HOME/.codex/skills/agent-translate"

for EXT_ROOT in "$HOME/.vscode/extensions" "$HOME/.cursor/extensions" "$HOME/.antigravity/extensions"; do
  rm -f "$EXT_ROOT/agent-translate.agent-translate-0.1.0"
done

echo "✅ Uninstalled cleanly. (User config at ~/.config/agent-translate preserved)"
