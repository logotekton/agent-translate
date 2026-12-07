#!/usr/bin/env python3
"""
Unified CLI for Agent Translate v2 — Live Agentic Interpreter & Sidekick.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.agentic_engine import (
    ask_sidekick,
    interpret_reply,
    load_cards,
    load_config,
    resolve_gemini_api_key,
    save_config,
    sync_live_english_replies,
)
from core.live_daemon import (
    ensure_daemon_running,
    is_daemon_running,
    read_live_status,
    stop_daemon,
)
from core.session_context import get_latest_agent_reply
from core.tui_panel import launch_split_with_agent, run_live_tui


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="agent-translate",
        description="Live Agentic Interpreter & Sidekick Panel for Claude Code, Antigravity, and Codex.",
    )
    sub = parser.add_subparsers(dest="cmd")

    p_panel = sub.add_parser("panel", help="Open live auto-following terminal interpreter panel")
    p_panel.add_argument("--agent", default=None, help="Filter agent (Claude Code | Codex | Antigravity | auto)")

    p_split = sub.add_parser("split", help="Launch claude or codex with a right-hand live interpreter split pane")
    p_split.add_argument("target", nargs=argparse.REMAINDER, help="Command to run (e.g. claude or codex)")

    p_daemon = sub.add_parser("daemon", help="Manage background live watcher daemon")
    p_daemon.add_argument("action", choices=["start", "stop", "status"])

    p_tr = sub.add_parser("interpret", help="Interpret English text with session & codebase context")
    p_tr.add_argument("text", nargs="?", default="")
    p_tr.add_argument("--stdin", action="store_true")
    p_tr.add_argument("--agent", default=None)
    p_tr.add_argument("--refresh", action="store_true")
    p_tr.add_argument("--json", action="store_true")

    p_last = sub.add_parser("latest", help="Interpret the latest agent reply from session transcripts")
    p_last.add_argument("--agent", default=None)
    p_last.add_argument("--json", action="store_true")

    p_ask = sub.add_parser("ask", help="Ask Sidekick a follow-up question on the latest card")
    p_ask.add_argument("question", help="Question or preset (easy | risk | reply)")
    p_ask.add_argument("--card-id", default="")
    p_ask.add_argument("--json", action="store_true")

    p_cfg = sub.add_parser("config", help="View or update settings")
    p_cfg.add_argument("--get", action="store_true")
    p_cfg.add_argument("--runtime", choices=["auto", "codex", "agy", "claude", "gemini"], default=None)
    p_cfg.add_argument("--set-key", default=None)
    p_cfg.add_argument("--model", default=None)
    p_cfg.add_argument("--auto-watch", choices=["on", "off"], default=None)

    args = parser.parse_args()

    try:
        if args.cmd in (None, "panel"):
            return run_live_tui(agent_filter=getattr(args, "agent", None))

        if args.cmd == "split":
            cmd_str = " ".join(args.target).strip() or "claude"
            return launch_split_with_agent(cmd_str)

        if args.cmd == "daemon":
            if args.action == "start":
                ok = ensure_daemon_running()
                print(json.dumps({"running": ok, "status": read_live_status()}, ensure_ascii=False))
            elif args.action == "stop":
                stop_daemon()
                print(json.dumps({"running": False}, ensure_ascii=False))
            else:
                print(
                    json.dumps(
                        {"running": is_daemon_running(), "status": read_live_status(), "cards": len(load_cards())},
                        ensure_ascii=False,
                        indent=2,
                    )
                )
            return 0

        if args.cmd == "interpret":
            raw = sys.stdin.read() if args.stdin else (args.text or sys.stdin.read())
            card = interpret_reply(raw, preferred_agent=args.agent, force_refresh=args.refresh)
            if args.json:
                print(json.dumps(card.to_dict(), ensure_ascii=False, indent=2))
            else:
                print(f"📌 {card.headline}\n\n⚡ 요약:\n" + "\n".join(f"- {b}" for b in card.tldr))
                print(f"\n🎯 결정 사항: {card.action_needed}\n\n{card.translated_markdown}")
            return 0

        if args.cmd == "latest":
            found = get_latest_agent_reply(preferred_agent=args.agent, english_only=True) or get_latest_agent_reply(
                preferred_agent=args.agent, english_only=False
            )
            if not found:
                raise ValueError("최근 세션에서 에이전트 답변을 찾지 못했습니다.")
            t, ctx = found
            card = interpret_reply(t.text, explicit_ctx=ctx, turn_id=t.turn_id)
            if args.json:
                print(json.dumps(card.to_dict(), ensure_ascii=False, indent=2))
            else:
                print(f"[{card.agent} · {card.project}] 📌 {card.headline}\n")
                for b in card.tldr:
                    print(f"  • {b}")
                print(f"\n🎯 {card.action_needed}\n\n{card.translated_markdown}")
            return 0

        if args.cmd == "ask":
            updated = ask_sidekick(args.card_id, args.question)
            if args.json:
                print(json.dumps(updated, ensure_ascii=False, indent=2))
            else:
                latest_qa = (updated.get("qa_thread") or [{}])[-1]
                print(f"🙋 {latest_qa.get('question')}\n\n{latest_qa.get('answer')}")
            return 0

        if args.cmd == "config":
            updates = {}
            if args.runtime:
                updates["runtime"] = args.runtime
            if args.set_key is not None:
                updates["gemini_api_key"] = args.set_key.strip()
            if args.model:
                updates["gemini_model"] = args.model.strip()
            if args.auto_watch:
                updates["auto_watch"] = args.auto_watch == "on"
            cfg = save_config(updates) if updates else load_config()
            print(
                json.dumps(
                    {
                        **cfg,
                        "has_api_key": bool(resolve_gemini_api_key(cfg)),
                        "gemini_api_key": "(configured)" if resolve_gemini_api_key(cfg) else "",
                        "daemon_running": is_daemon_running(),
                    },
                    ensure_ascii=False,
                    indent=2,
                )
            )
            return 0

    except Exception as exc:
        if getattr(args, "json", False):
            print(json.dumps({"error": str(exc)}, ensure_ascii=False))
        else:
            print(f"Error: {exc}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
