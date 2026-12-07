#!/usr/bin/env python3
"""
Interactive Live Terminal Sidekick Panel (`agent-translate panel`)
for Claude Code, Codex, and Antigravity terminal workflows.

Designed to sit in a right-hand split pane (`tmux`, Ghostty `Cmd+D`, iTerm2, VS Code Terminal):
- Auto-follows English replies in real time (zero dragging needed!)
- Displays Headline, 3-bullet TL;DR, Decision/Action Point, Inspected Files, Full Korean Translation, and Context Notes
- Supports instant interactive Sidekick commands right in the terminal:
  `/easy` (쉽게 설명), `/risk` (리스크 점검), `/reply` (답장 추천), `/now` (방금 답변 즉시 통역),
  `/copy1` or `/copy2` (추천 답장 클립보드 복사), or any free-form Korean question!
"""

from __future__ import annotations

import os
import select
import shutil
import subprocess
import sys
import textwrap
import threading
import time
from typing import Optional

from .agentic_engine import ask_sidekick, interpret_reply, load_cards
from .live_daemon import read_live_status, run_watcher_loop
from .session_context import get_latest_agent_reply

RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"
BLUE = "\033[38;5;75m"
GREEN = "\033[38;5;78m"
YELLOW = "\033[38;5;221m"
RED = "\033[38;5;203m"
CYAN = "\033[38;5;117m"
GRAY = "\033[38;5;245m"


def _copy_clipboard(text: str) -> bool:
    if shutil.which("pbcopy"):
        proc = subprocess.run(["pbcopy"], input=text, text=True)
        return proc.returncode == 0
    return False


def _term_width() -> int:
    try:
        return max(48, min(110, shutil.get_terminal_size((78, 30)).columns - 2))
    except Exception:
        return 76


def _wrap_md(text: str, width: int, indent: str = "  ") -> str:
    out_lines = []
    in_code = False
    for raw in (text or "").splitlines():
        if raw.strip().startswith("```"):
            in_code = not in_code
            out_lines.append(f"{indent}{GRAY}{raw}{RESET}")
            continue
        if in_code:
            out_lines.append(f"{indent}{CYAN}{raw}{RESET}")
            continue
        if not raw.strip():
            out_lines.append("")
            continue
        wrapped = textwrap.wrap(
            raw,
            width=max(30, width - len(indent)),
            replace_whitespace=False,
            drop_whitespace=False,
        )
        for w in wrapped or [raw]:
            out_lines.append(f"{indent}{w}")
    return "\n".join(out_lines)


def _render_card_screen(
    card: Optional[dict],
    live_status: dict,
    agent_filter: Optional[str],
    flash_msg: str = "",
) -> str:
    w = _term_width()
    sep = f"{GRAY}{'─' * w}{RESET}"
    lines = ["\033[2J\033[H"]  # Clear screen + home cursor

    scope_label = agent_filter or "Claude · Antigravity · Codex"
    lines.append(
        f"{BOLD}{GREEN}🟢 실시간 에이전트 통역 패널{RESET} {DIM}({scope_label} · 메인 토큰 0){RESET}"
    )

    if live_status.get("state") == "interpreting":
        lines.append(
            f"{YELLOW}🔍 [{live_status.get('agent')} · {live_status.get('project')}] 새 영어 답변 감지! 프로젝트 코드 대조 통역 중...{RESET}"
        )
    if flash_msg:
        lines.append(f"{CYAN}✨ {flash_msg}{RESET}")
    lines.append(sep)

    if not card:
        lines.append("")
        lines.append(f"  {BOLD}🛰️  영어 답변이 나오면 드래그 없이 자동으로 여기에 통역됩니다.{RESET}")
        lines.append(f"  {DIM}• 왼쪽 창에서 에이전트가 영어로 답하면 핵심 요약·결정 포인트·전문 통역이 자동 표시됩니다.{RESET}")
        lines.append(f"  {DIM}• 지금 바로 직전 답변을 통역하려면 아래에 /now 입력 후 Enter를 누르세요.{RESET}")
        lines.append("")
        lines.append(sep)
        lines.append(f"{DIM}명령어: /now 방금답변통역 | /easy 쉽게설명 | /risk 리스크점검 | /q 종료 | 자유 질문 입력{RESET}")
        return "\n".join(lines)

    # Header
    lines.append(
        f"{BOLD}{BLUE}[{card.get('agent')} · {card.get('project')}]{RESET}  {DIM}{card.get('engine_used', '')}{RESET}"
    )
    lines.append(f"{BOLD}📌 {card.get('headline', '')}{RESET}")

    inspected = card.get("inspected_files") or []
    if inspected:
        lines.append(f"{DIM}📂 참조한 코드: {', '.join(inspected)}{RESET}")
    lines.append("")

    # TL;DR
    tldr = card.get("tldr") or []
    if tldr:
        lines.append(f"{BOLD}{CYAN}⚡ 핵심 요약 (TL;DR){RESET}")
        for b in tldr:
            lines.append(_wrap_md(f"• {b}", w, indent="  "))
        lines.append("")

    # Decision & Action
    d_status = card.get("decision_status", "none")
    d_color, d_label = {
        "choice": (YELLOW, "🟡 선택 대기 중"),
        "confirm": (YELLOW, "🟠 실행 승인 대기"),
        "warning": (RED, "🔴 주의 · 확인 필요"),
    }.get(d_status, (GREEN, "🟢 조치 불필요"))

    lines.append(f"{BOLD}{d_color}{d_label} — 내가 결정/확인할 사항{RESET}")
    lines.append(_wrap_md(card.get("action_needed", ""), w, indent="  "))

    replies = card.get("suggested_replies") or []
    for idx, r in enumerate(replies[:2], start=1):
        lines.append(
            f"  {DIM}[/{idx} 입력 시 복사]{RESET} {BOLD}{r.get('label')}:{RESET} \"{r.get('prompt')}\""
        )
    lines.append("")

    # Full Grounded Translation
    lines.append(f"{BOLD}{CYAN}📖 코드베이스 맥락 반영 전문 통역{RESET}")
    lines.append(_wrap_md(card.get("translated_markdown", ""), w, indent="  "))

    # Context Notes
    notes = card.get("context_notes") or []
    if notes:
        lines.append("")
        lines.append(f"{BOLD}{CYAN}💡 코드 맥락 해설{RESET}")
        for n in notes:
            lines.append(_wrap_md(f"• {n.get('term')}: {n.get('meaning')}", w, indent="  "))

    # Sidekick Q&A Thread
    qa_list = card.get("qa_thread") or []
    if qa_list:
        lines.append("")
        lines.append(f"{BOLD}{YELLOW}💬 미니 사이드킥 문답{RESET}")
        for q in qa_list[-3:]:
            lines.append(f"  {BOLD}{BLUE}🙋 {q.get('question')}{RESET}")
            lines.append(_wrap_md(q.get("answer", ""), w, indent="    "))

    lines.append("")
    lines.append(sep)
    lines.append(
        f"{DIM}단축명령: /easy 쉽게설명 · /risk 리스크점검 · /reply 답장추천 · /1 /2 추천답장복사 · /now 즉시통역 · /q 종료{RESET}"
    )
    return "\n".join(lines)


def _pick_card(agent_filter: Optional[str]) -> Optional[dict]:
    cards = load_cards(20)
    if not cards:
        return None
    if agent_filter and agent_filter.lower() not in ("auto", "all"):
        for c in cards:
            if (c.get("agent") or "").lower() == agent_filter.lower():
                return c
    return cards[0]


def run_live_tui(agent_filter: Optional[str] = None) -> int:
    threading.Thread(target=run_watcher_loop, daemon=True).start()
    last_render_sig = ""
    flash_msg = ""

    def render(force: bool = False) -> Optional[dict]:
        nonlocal last_render_sig, flash_msg
        card = _pick_card(agent_filter)
        status = read_live_status()
        sig = f"{card.get('id') if card else 'none'}:{len((card or {}).get('qa_thread') or [])}:{status.get('state')}:{flash_msg}"
        if force or sig != last_render_sig:
            last_render_sig = sig
            sys.stdout.write(_render_card_screen(card, status, agent_filter, flash_msg))
            sys.stdout.write(f"\n{BOLD}사이드킥 질문 또는 명령어 > {RESET}")
            sys.stdout.flush()
            flash_msg = ""
        return card

    current_card = render(force=True)

    try:
        while True:
            rlist, _, _ = select.select([sys.stdin], [], [], 1.5)
            if not rlist:
                current_card = render(force=False)
                continue

            line = sys.stdin.readline()
            if not line:
                break
            cmd = line.strip()
            if not cmd:
                current_card = render(force=True)
                continue

            if cmd in ("/q", "/quit", "exit"):
                print("\n실시간 통역 패널을 종료합니다.")
                return 0

            if cmd == "/now":
                sys.stdout.write(f"\n{YELLOW}🔍 최근 세션 답변을 조회해 맥락 통역 중...{RESET}\n")
                sys.stdout.flush()
                found = get_latest_agent_reply(preferred_agent=agent_filter, english_only=True) or get_latest_agent_reply(
                    preferred_agent=agent_filter, english_only=False
                )
                if found:
                    t, ctx = found
                    interpret_reply(t.text, explicit_ctx=ctx, turn_id=t.turn_id, force_refresh=True)
                    flash_msg = "방금 답변 통역이 완료되었습니다!"
                else:
                    flash_msg = "통역할 최근 답변을 찾지 못했습니다."
                current_card = render(force=True)
                continue

            if cmd in ("/1", "/2", "/copy1", "/copy2") and current_card:
                idx = 0 if "1" in cmd else 1
                replies = current_card.get("suggested_replies") or []
                if idx < len(replies):
                    _copy_clipboard(replies[idx].get("prompt", ""))
                    flash_msg = f"클립보드에 추천 답장이 복사되었습니다: \"{replies[idx].get('prompt')}\""
                current_card = render(force=True)
                continue

            if current_card:
                q_arg = cmd[1:] if cmd in ("/easy", "/risk", "/reply") else cmd
                sys.stdout.write(f"\n{YELLOW}🤖 사이드킥 에이전트가 프로젝트 코드를 확인하며 답변 작성 중...{RESET}\n")
                sys.stdout.flush()
                try:
                    ask_sidekick(current_card["id"], q_arg)
                    flash_msg = "사이드킥 답변이 추가되었습니다!"
                except Exception as err:
                    flash_msg = f"오류: {err}"
                current_card = render(force=True)
            else:
                flash_msg = "먼저 영어 답변이 감지되거나 /now 를 실행해 주세요."
                render(force=True)

    except KeyboardInterrupt:
        print("\n종료합니다.")
    return 0


def launch_split_with_agent(target_cmd: str) -> int:
    """
    Launches `claude` or `codex` with a live right-hand interpreter split pane!
    Supports tmux automatically, or macOS iTerm2 / Terminal.app split/companion window.
    """
    agent_label = "Claude Code" if "claude" in target_cmd else ("Codex" if "codex" in target_cmd else "auto")
    panel_exe = os.path.expanduser("~/.local/bin/agent-translate")
    panel_cmd = f"{panel_exe} panel --agent '{agent_label}'"

    ensure_daemon_running()

    # 1. Inside tmux -> split right 42% pane cleanly!
    if os.environ.get("TMUX") and shutil.which("tmux"):
        subprocess.run(["tmux", "split-window", "-h", "-p", "42", "-d", panel_cmd])
        return os.system(target_cmd) >> 8

    # 2. Inside macOS iTerm2 -> native vertical split!
    term_prog = os.environ.get("TERM_PROGRAM", "")
    if sys.platform == "darwin" and term_prog == "iTerm.app":
        osa = (
            'tell application "iTerm2"\n'
            "  tell current session of current window\n"
            f'    set newSession to (split vertically with default profile command "{panel_cmd}")\n'
            "  end tell\n"
            "end tell"
        )
        subprocess.run(["osascript", "-e", osa], capture_output=True)
        return os.system(target_cmd) >> 8

    # 3. Fallback on macOS Terminal.app / Ghostty -> open a companion Terminal window beside it
    if sys.platform == "darwin":
        osa = f'tell application "Terminal" to do script "{panel_cmd}"'
        subprocess.run(["osascript", "-e", osa], capture_output=True)
        return os.system(target_cmd) >> 8

    print(f"💡 오른쪽 분할 창에서 `{panel_cmd}` 를 실행해 실시간 통역 패널을 여세요.")
    return os.system(target_cmd) >> 8
