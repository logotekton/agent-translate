#!/usr/bin/env python3
"""End-to-end tests for Agent Translate v2 — Live Agentic Interpreter & Sidekick."""

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.session_context import clean_terminal_selection, needs_korean_interpretation
from core.workspace_scout import scout_context_for_text


class AgenticInterpreterTests(unittest.TestCase):
    def test_english_vs_korean_with_code_detection(self):
        # Korean explanation with big English code block MUST NOT trigger false English detection
        ko_with_code = (
            "인증 미들웨어의 토큰 갱신 오류를 수정했습니다.\n\n"
            "```typescript\n"
            "export async function refreshAccessToken(client: AuthClient) {\n"
            "  const token = await client.issueNewToken({ retry: true });\n"
            "  return token;\n"
            "}\n"
            "```"
        )
        self.assertFalse(needs_korean_interpretation(ko_with_code))

        # English prose answer MUST trigger live Korean interpretation
        en_reply = (
            "I updated `refreshAccessToken()` in `src/auth.ts` so concurrent requests share "
            "a single in-flight promise instead of triggering duplicate token rotations."
        )
        self.assertTrue(needs_korean_interpretation(en_reply))

    def test_autonomous_workspace_scout_finds_referenced_file_and_symbol(self):
        msg = "Check `needs_korean_interpretation` inside `core/session_context.py:85`."
        snippets = scout_context_for_text(str(ROOT), msg)
        self.assertTrue(len(snippets) >= 1)
        self.assertEqual(snippets[0].rel_path, "core/session_context.py")
        self.assertIn("def needs_korean_interpretation", snippets[0].snippet)

    def test_tui_box_cleaning(self):
        raw = "╭──────────╮\n│ ⏺ Done!  │\n╰──────────╯"
        self.assertEqual(clean_terminal_selection(raw), "Done!")

    def test_mcp_server_v2_tools_and_resource(self):
        proc = subprocess.Popen(
            [sys.executable, str(ROOT / "core" / "mcp_server.py")],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        reqs = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-03-26"}},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
            {"jsonrpc": "2.0", "id": 3, "method": "resources/read", "params": {"uri": "ui://agent-translate/app.html"}},
        ]
        out, _ = proc.communicate("\n".join(json.dumps(r) for r in reqs) + "\n", timeout=10)
        lines = [json.loads(ln) for ln in out.strip().splitlines() if ln.strip()]
        self.assertEqual(len(lines), 3)
        tool_names = [t["name"] for t in lines[1]["result"]["tools"]]
        self.assertIn("open_translator", tool_names)
        self.assertIn("app_ask_sidekick", tool_names)
        self.assertIn("app_poll_live", tool_names)
        self.assertIn("실시간 자동 통역 중", lines[2]["result"]["contents"][0]["text"])


if __name__ == "__main__":
    unittest.main()
