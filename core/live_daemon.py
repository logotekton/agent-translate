#!/usr/bin/env python3
"""
Background Live Watcher Daemon for Agent Translate.

Continuously watches active session transcripts across Claude Code, Antigravity,
and Codex (every ~2s, tail-only <10ms CPU). The moment a new English assistant reply
appears, it updates `live_status.json` ("interpreting") so open panels show live
progress immediately, runs the Agentic Interpreter (with workspace file scouting),
and writes the finished `InterpretationCard` to `cards.json`.
"""

from __future__ import annotations

import fcntl
import json
import os
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.agentic_engine import (
    CONFIG_DIR,
    MAX_CARDS,
    interpret_reply,
    load_cards,
    load_config,
)
from core.session_context import scan_recent_english_replies

STATUS_PATH = CONFIG_DIR / "live_status.json"
LOCK_PATH = CONFIG_DIR / "watcher.lock"
PID_PATH = CONFIG_DIR / "watcher.pid"


def write_live_status(
    state: str,
    agent: str = "",
    project: str = "",
    preview: str = "",
    error: str = "",
) -> None:
    try:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        payload = {
            "state": state,  # "idle" | "interpreting" | "paused" | "error"
            "agent": agent,
            "project": project,
            "preview": preview[:140],
            "error": error[:200],
            "updated_at": time.time(),
        }
        tmp = STATUS_PATH.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        tmp.replace(STATUS_PATH)
    except Exception:
        pass


def read_live_status() -> dict:
    if not STATUS_PATH.exists():
        return {"state": "idle", "updated_at": 0}
    try:
        data = json.loads(STATUS_PATH.read_text(encoding="utf-8"))
        # Reset stale "interpreting" if process crashed >60s ago
        if data.get("state") == "interpreting" and (time.time() - data.get("updated_at", 0)) > 65:
            return {"state": "idle", "updated_at": time.time()}
        return data
    except Exception:
        return {"state": "idle", "updated_at": 0}


def is_daemon_running() -> bool:
    if not PID_PATH.exists():
        return False
    try:
        pid = int(PID_PATH.read_text().strip())
        os.kill(pid, 0)
        return True
    except Exception:
        return False


def ensure_daemon_running() -> bool:
    if is_daemon_running():
        return True
    try:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        log_fp = open(CONFIG_DIR / "watcher.log", "a", encoding="utf-8")
        subprocess.Popen(
            [sys.executable, str(Path(__file__).resolve())],
            stdout=log_fp,
            stderr=log_fp,
            stdin=subprocess.DEVNULL,
            start_new_session=True,
        )
        time.sleep(0.15)
        return is_daemon_running()
    except Exception:
        return False


def stop_daemon() -> None:
    if PID_PATH.exists():
        try:
            pid = int(PID_PATH.read_text().strip())
            os.kill(pid, signal.SIGTERM)
        except Exception:
            pass
        try:
            PID_PATH.unlink()
        except OSError:
            pass
    write_live_status("paused")


def run_watcher_loop() -> int:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    lock_fp = open(LOCK_PATH, "w")
    try:
        fcntl.flock(lock_fp.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return 0

    PID_PATH.write_text(str(os.getpid()), encoding="utf-8")
    running = True

    def _handle_sig(_sig, _frame):
        nonlocal running
        running = False

    if threading.current_thread() is threading.main_thread():
        signal.signal(signal.SIGTERM, _handle_sig)
        signal.signal(signal.SIGINT, _handle_sig)

    # Seed baseline: mark older historical turns (>10 minutes old) as seen so starting
    # the daemon doesn't suddenly translate 20 yesterday's sessions, while still picking up
    # the very latest active English reply if it happened within the last 10 minutes!
    seen_turn_ids = {c.get("id") for c in load_cards(MAX_CARDS)}
    initial_old = scan_recent_english_replies(max_age_seconds=86400, limit=15)
    now_init = time.time()
    kept_latest_recent = False
    for turn, ctx in initial_old:
        if (now_init - ctx.updated_at) <= 600 and not kept_latest_recent:
            kept_latest_recent = True  # Let the loop immediately interpret the freshest active English reply!
            continue
        seen_turn_ids.add(turn.turn_id)

    write_live_status("idle")

    while running:
        try:
            cfg = load_config()
            if not cfg.get("auto_watch", True):
                write_live_status("paused")
                time.sleep(3.0)
                continue

            # Refresh seen set from disk in case user triggered manual interpretation
            for c in load_cards(MAX_CARDS):
                if c.get("id"):
                    seen_turn_ids.add(c["id"])

            candidates = scan_recent_english_replies(max_age_seconds=3600, limit=3)
            for turn, ctx in candidates:
                if turn.turn_id in seen_turn_ids:
                    continue
                # Wait briefly (~0.6s) and re-verify turn_id is stable (in case agent is mid-write)
                time.sleep(0.6)
                recheck = scan_recent_english_replies(preferred_agent=ctx.agent, max_age_seconds=3600, limit=2)
                stable_turn: Optional[tuple] = None
                for rt, rctx in recheck:
                    if rt.turn_id == turn.turn_id:
                        stable_turn = (rt, rctx)
                        break
                if stable_turn is None:
                    continue

                st_turn, st_ctx = stable_turn
                write_live_status(
                    state="interpreting",
                    agent=st_ctx.agent,
                    project=st_ctx.project,
                    preview=st_turn.text.replace("\n", " ")[:120],
                )
                try:
                    interpret_reply(
                        raw_text=st_turn.text,
                        explicit_ctx=st_ctx,
                        turn_id=st_turn.turn_id,
                    )
                    seen_turn_ids.add(st_turn.turn_id)
                    write_live_status("idle")
                except Exception as err:
                    seen_turn_ids.add(st_turn.turn_id)
                    write_live_status("error", agent=st_ctx.agent, project=st_ctx.project, error=str(err))
                break

            interval = float(cfg.get("watch_interval_sec") or 2.2)
            time.sleep(max(1.2, min(interval, 10.0)))
        except Exception as outer_err:
            write_live_status("error", error=str(outer_err))
            time.sleep(3.0)

    try:
        PID_PATH.unlink()
    except OSError:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(run_watcher_loop())
