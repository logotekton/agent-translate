#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
echo "🚀 Installing Agent Translate v2 (Live Agentic Interpreter Sidekick)..."

# Clean up v1 popup helper if running so experience stays unified around the Live Panel
pkill -f "AgentTranslate.app/Contents/MacOS/AgentTranslate" 2>/dev/null || true
rm -rf "$HOME/Library/Services/AgentTranslate.app" 2>/dev/null || true

# 1. CLI & Split-Pane Launchers (`agent-translate`, `claude-ko`, `codex-ko`)
mkdir -p "$HOME/.local/bin"
chmod +x "$ROOT_DIR/bin/agent-translate" "$ROOT_DIR/bin/claude-ko" "$ROOT_DIR/bin/codex-ko" \
         "$ROOT_DIR/core/cli.py" "$ROOT_DIR/core/mcp_server.py" "$ROOT_DIR/core/live_daemon.py"
ln -sfn "$ROOT_DIR/bin/agent-translate" "$HOME/.local/bin/agent-translate"
ln -sfn "$ROOT_DIR/bin/claude-ko" "$HOME/.local/bin/claude-ko"
ln -sfn "$ROOT_DIR/bin/codex-ko" "$HOME/.local/bin/codex-ko"
echo "  ✓ CLI & split-pane wrappers installed: agent-translate, claude-ko, codex-ko"

# 2. Build MCP App single-file UI
if [ ! -f "$ROOT_DIR/mcp-app/dist/app.html" ]; then
  (cd "$ROOT_DIR/mcp-app" && npm install --no-audit --no-fund && npm run build)
fi

# 3. Antigravity Live Side Pane Plugin (~/.gemini/config/plugins/agent-translate)
AGY_PLUGIN_DIR="$HOME/.gemini/config/plugins/agent-translate"
rm -rf "$AGY_PLUGIN_DIR"
mkdir -p "$AGY_PLUGIN_DIR/mcp-app/dist"
cp "$ROOT_DIR/plugin.json" "$ROOT_DIR/mcp_config.json" "$AGY_PLUGIN_DIR/"
cp -R "$ROOT_DIR/assets" "$ROOT_DIR/core" "$ROOT_DIR/bin" "$ROOT_DIR/skills" "$AGY_PLUGIN_DIR/"
cp "$ROOT_DIR/mcp-app/dist/app.html" "$AGY_PLUGIN_DIR/mcp-app/dist/app.html"
echo "  ✓ Antigravity Live Side Pane plugin updated (~/.gemini/config/plugins/agent-translate)"

# 4. Claude Code & Codex Plugins / Skills
if [ -d "$HOME/.claude" ]; then
  mkdir -p "$HOME/.claude/skills"
  ln -sfn "$ROOT_DIR/skills/agent-translate" "$HOME/.claude/skills/agent-translate"
  echo "  ✓ Claude Code integration linked"
fi
if [ -d "$HOME/.codex" ]; then
  mkdir -p "$HOME/.codex/skills"
  ln -sfn "$ROOT_DIR/skills/agent-translate" "$HOME/.codex/skills/agent-translate"
  echo "  ✓ Codex integration linked"
fi

# 5. Start Background Zero-Drag Live Watcher Daemon
"$HOME/.local/bin/agent-translate" daemon stop >/dev/null 2>&1 || true
"$HOME/.local/bin/agent-translate" daemon start >/dev/null
echo "  ✓ Background zero-drag English reply watcher daemon started"

echo ""
echo "🎉 설치 완료! 이제 드래그나 별도 API 키 없이 영어 답변이 나올 때마다 자동 통역됩니다:"
echo "   • Antigravity : 우측 보조 패널 '+' 메뉴 → '🌐 실시간 통역' 열기"
echo "   • Claude Code : 터미널에서 'claude-ko' 실행 (또는 우측 분할 창에 'agent-translate panel')"
echo "   • Codex       : 터미널에서 'codex-ko' 실행 (또는 우측 분할 창에 'agent-translate panel')"
