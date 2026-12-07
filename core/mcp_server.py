#!/usr/bin/env python3
"""
Zero-dependency MCP Server + SEP-1865 Live Interpreter Sidekick App
for Antigravity, Claude Code, and Codex.

Automatically starts the background zero-drag Live Watcher Daemon (`live_daemon.py`)
so English replies across Claude Code, Antigravity, and Codex are interpreted in real time.
"""

from __future__ import annotations

import json
import os
import sys
import threading
from pathlib import Path
from typing import Any, Dict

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
    run_watcher_loop,
    stop_daemon,
)
from core.session_context import get_latest_agent_reply

APP_URI = "ui://agent-translate/app.html"
APP_HTML_PATH = ROOT / "mcp-app" / "dist" / "app.html"


def _safe_config() -> dict:
    cfg = load_config()
    has_key = bool(resolve_gemini_api_key(cfg))
    raw_k = str(cfg.get("gemini_api_key") or "")
    return {
        **cfg,
        "gemini_api_key": (f"••••••••{raw_k[-4:]}" if len(raw_k) > 4 else ("(env)" if has_key else "")),
        "has_api_key": has_key,
        "daemon_running": is_daemon_running(),
    }


def _full_state_snapshot() -> dict:
    return {
        "config": _safe_config(),
        "liveStatus": read_live_status(),
        "cards": load_cards(20),
    }


TOOLS = [
    {
        "name": "open_translator",
        "title": "🌐 실시간 에이전트 통역 (Live Interpreter)",
        "description": (
            "Opens the Live Agentic Interpreter side panel. Automatically watches English replies "
            "across Antigravity, Claude Code, and Codex, inspects workspace files for context, "
            "and provides TL;DR, Decision Points, Full Translation, and Sidekick Q&A at 0 main-agent token cost."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "interpret_latest_now": {
                    "type": "boolean",
                    "description": "Immediately interpret the most recent agent reply upon opening.",
                }
            },
        },
        "_meta": {
            "ui": {
                "resourceUri": APP_URI,
                "visibility": ["model", "app"],
            },
            "com.google.antigravity/ui": {
                "entrypoints": [
                    {"type": "aux_pane", "title": "🌐 실시간 통역"},
                    {"type": "global", "title": "🌐 실시간 통역"},
                ]
            },
        },
    },
    {
        "name": "app_poll_live",
        "title": "Poll Live Interpreter Feed",
        "description": "App-only: returns live watcher status, settings, and interpreted cards.",
        "inputSchema": {"type": "object", "properties": {}},
        "_meta": {"ui": {"visibility": ["app"]}},
    },
    {
        "name": "app_interpret_latest",
        "title": "Interpret Latest Reply Now",
        "description": "App-only: immediately interprets the latest assistant reply from session logs.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "agent": {"type": "string"},
                "force": {"type": "boolean"},
            },
        },
        "_meta": {"ui": {"visibility": ["app"]}},
    },
    {
        "name": "app_interpret_custom",
        "title": "Interpret Custom Text",
        "description": "App-only: interprets pasted English text using active workspace & session context.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string"},
                "agent": {"type": "string"},
            },
            "required": ["text"],
        },
        "_meta": {"ui": {"visibility": ["app"]}},
    },
    {
        "name": "app_ask_sidekick",
        "title": "Ask Sidekick Follow-up Question",
        "description": "App-only: asks the read-only Sidekick Agent a follow-up question about an interpreted card.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "cardId": {"type": "string"},
                "question": {"type": "string"},
            },
            "required": ["question"],
        },
        "_meta": {"ui": {"visibility": ["app"]}},
    },
    {
        "name": "app_update_settings",
        "title": "Update Live Interpreter Settings",
        "description": "App-only: toggles auto-watch or sets runtime/API key.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "autoWatch": {"type": "boolean"},
                "runtime": {"type": "string"},
                "apiKey": {"type": "string"},
                "geminiModel": {"type": "string"},
            },
        },
        "_meta": {"ui": {"visibility": ["app"]}},
    },
]


def _handle_tool_call(name: str, args: Dict[str, Any]) -> Dict[str, Any]:
    try:
        if name == "open_translator":
            ensure_daemon_running()
            if (args or {}).get("interpret_latest_now"):
                found = get_latest_agent_reply()
                if found:
                    turn, ctx = found
                    interpret_reply(turn.text, explicit_ctx=ctx, turn_id=turn.turn_id)
            snap = _full_state_snapshot()
            return {
                "content": [
                    {
                        "type": "text",
                        "text": "🌐 실시간 에이전트 통역 패널이 활성화되었습니다 (영어 답변 자동 감지 중).",
                    }
                ],
                "structuredContent": snap,
            }

        if name == "app_poll_live":
            cfg = load_config()
            if cfg.get("auto_watch", True) and not is_daemon_running():
                ensure_daemon_running()
            return {
                "content": [{"type": "text", "text": "ok"}],
                "structuredContent": _full_state_snapshot(),
            }

        if name == "app_interpret_latest":
            pref = (args or {}).get("agent") or None
            # Prefer latest English reply; if none, interpret very latest reply anyway
            found = get_latest_agent_reply(preferred_agent=pref, english_only=True) or get_latest_agent_reply(
                preferred_agent=pref, english_only=False
            )
            if not found:
                raise ValueError("최근 세션에서 에이전트 답변을 찾지 못했습니다.")
            turn, ctx = found
            card = interpret_reply(
                turn.text,
                explicit_ctx=ctx,
                turn_id=turn.turn_id,
                force_refresh=bool((args or {}).get("force", False)),
            )
            snap = _full_state_snapshot()
            snap["activeCardId"] = card.id
            return {
                "content": [{"type": "text", "text": card.headline}],
                "structuredContent": snap,
            }

        if name == "app_interpret_custom":
            txt = str((args or {}).get("text") or "").strip()
            card = interpret_reply(
                txt,
                preferred_agent=(args or {}).get("agent") or None,
                force_refresh=True,
            )
            snap = _full_state_snapshot()
            snap["activeCardId"] = card.id
            return {
                "content": [{"type": "text", "text": card.headline}],
                "structuredContent": snap,
            }

        if name == "app_ask_sidekick":
            updated = ask_sidekick(
                card_id=str((args or {}).get("cardId") or ""),
                question=str((args or {}).get("question") or ""),
            )
            snap = _full_state_snapshot()
            snap["activeCardId"] = updated.get("id")
            return {
                "content": [{"type": "text", "text": "ok"}],
                "structuredContent": snap,
            }

        if name == "app_update_settings":
            updates: Dict[str, Any] = {}
            if isinstance(args.get("autoWatch"), bool):
                updates["auto_watch"] = args["autoWatch"]
                if args["autoWatch"]:
                    ensure_daemon_running()
                else:
                    stop_daemon()
            if isinstance(args.get("runtime"), str) and args["runtime"]:
                updates["runtime"] = args["runtime"]
            if isinstance(args.get("apiKey"), str) and args["apiKey"].strip():
                updates["gemini_api_key"] = args["apiKey"].strip()
            if isinstance(args.get("geminiModel"), str) and args["geminiModel"].strip():
                updates["gemini_model"] = args["geminiModel"].strip()
            if updates:
                save_config(updates)
            return {
                "content": [{"type": "text", "text": "saved"}],
                "structuredContent": _full_state_snapshot(),
            }

        return {
            "isError": True,
            "content": [{"type": "text", "text": f"Unknown tool: {name}"}],
        }
    except Exception as exc:
        return {
            "isError": True,
            "content": [{"type": "text", "text": f"Error: {exc}"}],
            "structuredContent": {**_full_state_snapshot(), "error": str(exc)},
        }


def _load_app_html() -> str:
    override = os.environ.get("AGENT_TRANSLATE_APP_HTML")
    target = Path(override) if override else APP_HTML_PATH
    if target.exists():
        return target.read_text(encoding="utf-8")
    return "<html><body><h3>Live Interpreter UI missing.</h3></body></html>"


def _send(msg: Dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(msg, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def main() -> int:
    if load_config().get("auto_watch", True):
        threading.Thread(target=run_watcher_loop, daemon=True).start()

    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            continue

        method = req.get("method", "")
        msg_id = req.get("id")
        params = req.get("params") or {}
        if msg_id is None:
            continue

        if method == "initialize":
            _send(
                {
                    "jsonrpc": "2.0",
                    "id": msg_id,
                    "result": {
                        "protocolVersion": params.get("protocolVersion") or "2025-03-26",
                        "capabilities": {
                            "tools": {"listChanged": False},
                            "resources": {"subscribe": False, "listChanged": False},
                        },
                        "serverInfo": {"name": "agent-translate", "version": "0.2.0"},
                    },
                }
            )
        elif method == "ping":
            _send({"jsonrpc": "2.0", "id": msg_id, "result": {}})
        elif method == "tools/list":
            _send({"jsonrpc": "2.0", "id": msg_id, "result": {"tools": TOOLS}})
        elif method == "tools/call":
            _send(
                {
                    "jsonrpc": "2.0",
                    "id": msg_id,
                    "result": _handle_tool_call(
                        params.get("name", ""), params.get("arguments") or {}
                    ),
                }
            )
        elif method == "resources/list":
            _send(
                {
                    "jsonrpc": "2.0",
                    "id": msg_id,
                    "result": {
                        "resources": [
                            {
                                "uri": APP_URI,
                                "name": "Live Agentic Interpreter",
                                "mimeType": "text/html;profile=mcp-app",
                                "_meta": {"ui": {"prefersBorder": False}},
                            }
                        ]
                    },
                }
            )
        elif method == "resources/read":
            if params.get("uri") == APP_URI:
                _send(
                    {
                        "jsonrpc": "2.0",
                        "id": msg_id,
                        "result": {
                            "contents": [
                                {
                                    "uri": APP_URI,
                                    "mimeType": "text/html;profile=mcp-app",
                                    "text": _load_app_html(),
                                    "_meta": {"ui": {"prefersBorder": False}},
                                }
                            ]
                        },
                    }
                )
            else:
                _send(
                    {
                        "jsonrpc": "2.0",
                        "id": msg_id,
                        "error": {"code": -32602, "message": "Unknown URI"},
                    }
                )
        else:
            _send(
                {
                    "jsonrpc": "2.0",
                    "id": msg_id,
                    "error": {"code": -32601, "message": f"Method not found: {method}"},
                }
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
