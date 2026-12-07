#!/usr/bin/env python3
"""
Live session transcript parser & English reply detector across:
- Claude Code (~/.claude/projects/*/*.jsonl)
- Antigravity (~/.gemini/antigravity/brain/*/.system_generated/logs/transcript.jsonl)
- Codex (~/.codex/sessions/*/*/*/*.jsonl)
"""

from __future__ import annotations

import glob
import hashlib
import json
import os
import re
import time
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import List, Optional, Tuple

MAX_TAIL_BYTES = 512 * 1024
RECENT_FILES_PER_AGENT = 10
INTERNAL_SENTINEL = "AGENT_INTERPRETER_INTERNAL"

_BOX_GUTTER_LEFT = re.compile(r"^[ \t]*(?:[│┃┆┊║▏▎▍▌▋▊▉╭╰├╟╠⏺●⎿❯›]+[ \t]*)+")
_BOX_GUTTER_RIGHT = re.compile(r"[ \t]*[│┃┆┊║▕╮╯┤╢╣]+[ \t]*$")
_BOX_BORDER_LINE = re.compile(r"^[ \t]*[╭╮╰╯─━═╌╍┄┅┈┉┬┴┼├┤]+[ \t]*$")
_USER_REQ_TAG = re.compile(r"<USER_REQUEST>\s*(.*?)\s*</USER_REQUEST>", re.DOTALL)
_ALNUM_NORM = re.compile(r"[^a-zA-Z0-9가-힣]+")

_FENCED_RE = re.compile(r"```[\s\S]*?```", re.MULTILINE)
_INLINE_RE = re.compile(r"`[^`\n]+`")
_URL_RE = re.compile(r"(?:https?|file|customization|sidecar)://[^\s)>\]]+")
_FILE_URI_RE = re.compile(r"file://(/[A-Za-z0-9_./-]+)")
_HANGUL_RE = re.compile(r"[가-힣]")
_LATIN_WORD_RE = re.compile(r"\b[A-Za-z]{2,}\b")
_LATIN_CHAR_RE = re.compile(r"[A-Za-z]")


@dataclass
class TurnMessage:
    role: str  # "user" | "assistant"
    text: str
    turn_id: str = ""


@dataclass
class SessionContext:
    agent: str
    project: str
    session_id: str
    workspace_cwd: str
    matched_exact: bool
    recent_turns: List[TurnMessage]
    updated_at: float

    def to_dict(self) -> dict:
        d = asdict(self)
        d["recent_turns"] = [asdict(t) for t in self.recent_turns]
        return d

    def format_for_prompt(self, max_chars: int = 2400) -> str:
        header = (
            f"Agent: {self.agent} | Project: {self.project} | "
            f"Workspace: {self.workspace_cwd or '(unknown)'}"
        )
        if not self.recent_turns:
            return header
        budget = max_chars
        collected: List[str] = []
        for turn in reversed(self.recent_turns):
            role_label = "User" if turn.role == "user" else "Assistant"
            snippet = turn.text.strip()
            if len(snippet) > 650:
                snippet = snippet[:340] + "\n...\n" + snippet[-260:]
            entry = f"[{role_label}]:\n{snippet}"
            if budget - len(entry) < 0 and collected:
                break
            collected.append(entry)
            budget -= len(entry)
        collected.reverse()
        return header + "\n\n" + "\n\n".join(collected)


def needs_korean_interpretation(text: str) -> bool:
    """
    Determines whether an assistant message is predominantly in English (prose-wise),
    ignoring fenced code blocks, inline code identifiers, and URLs so Korean messages
    containing large code snippets are NOT falsely flagged.
    """
    if not text or INTERNAL_SENTINEL in text:
        return False
    prose = _FENCED_RE.sub(" ", text)
    prose = _INLINE_RE.sub(" ", prose)
    prose = _URL_RE.sub(" ", prose)
    prose = prose.strip()
    if len(prose) < 25:
        return False

    hangul_count = len(_HANGUL_RE.findall(prose))
    latin_words = _LATIN_WORD_RE.findall(prose)
    latin_chars = len(_LATIN_CHAR_RE.findall(prose))

    if len(latin_words) < 6:
        return False
    # Each Korean syllable carries ~2.2x information density of a Latin letter
    weighted_ko = hangul_count * 2.2
    ratio_ko = weighted_ko / max(1.0, weighted_ko + latin_chars)
    return ratio_ko < 0.28


def clean_terminal_selection(raw: str) -> str:
    if not raw:
        return ""
    lines = raw.splitlines()
    non_empty = [ln for ln in lines if ln.strip()]
    if not non_empty:
        return raw.strip()

    bordered_count = sum(
        1 for ln in non_empty if _BOX_GUTTER_LEFT.match(ln) or _BOX_BORDER_LINE.match(ln)
    )
    strip_gutters = bordered_count >= max(2, int(len(non_empty) * 0.5))

    cleaned: List[str] = []
    for ln in lines:
        if _BOX_BORDER_LINE.match(ln):
            continue
        if strip_gutters:
            ln = _BOX_GUTTER_LEFT.sub("", ln)
            ln = _BOX_GUTTER_RIGHT.sub("", ln)
        else:
            ln = re.sub(r"^[ \t]*[⏺⎿][ \t]+", "", ln)
        cleaned.append(ln.rstrip())
    return "\n".join(cleaned).strip()


def _norm_for_match(text: str) -> str:
    return _ALNUM_NORM.sub("", text).lower()


def _make_turn_id(agent: str, session_id: str, idx: int, text: str) -> str:
    digest = hashlib.sha1(f"{agent}:{session_id}:{idx}:{text[:200]}".encode("utf-8")).hexdigest()[:14]
    return digest


def _read_tail_lines(path: str, max_bytes: int = MAX_TAIL_BYTES) -> List[str]:
    try:
        size = os.path.getsize(path)
        with open(path, "rb") as fp:
            if size > max_bytes:
                fp.seek(size - max_bytes)
                raw = fp.read().decode("utf-8", errors="ignore")
                nl = raw.find("\n")
                if nl != -1:
                    raw = raw[nl + 1 :]
            else:
                raw = fp.read().decode("utf-8", errors="ignore")
        return [ln for ln in raw.splitlines() if ln.strip()]
    except OSError:
        return []


def _parse_claude_transcript(path: str) -> Tuple[str, str, str, List[TurnMessage]]:
    parent = os.path.basename(os.path.dirname(path))
    parts = [p for p in parent.split("-") if p]
    project = "-".join(parts[2:]) if (len(parts) >= 3 and parts[0] == "Users") else parent
    session_id = os.path.splitext(os.path.basename(path))[0]
    workspace_cwd = ""
    turns: List[TurnMessage] = []

    for line in _read_tail_lines(path):
        if INTERNAL_SENTINEL in line:
            return project, session_id, workspace_cwd, []
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not workspace_cwd and isinstance(obj.get("cwd"), str) and os.path.isdir(obj["cwd"]):
            workspace_cwd = obj["cwd"]
        t = obj.get("type")
        if t not in ("user", "assistant") or obj.get("isMeta"):
            continue
        msg = obj.get("message") or {}
        content = msg.get("content")
        texts: List[str] = []
        if isinstance(content, str):
            texts.append(content)
        elif isinstance(content, list):
            for blk in content:
                if isinstance(blk, dict) and blk.get("type") == "text" and blk.get("text"):
                    texts.append(blk["text"])
        joined = "\n".join(texts).strip()
        if not joined or joined.startswith("<local-command") or joined.startswith("<command-name>"):
            continue
        if turns and turns[-1].role == t:
            turns[-1].text += "\n\n" + joined
            turns[-1].turn_id = _make_turn_id("Claude Code", session_id, len(turns) - 1, turns[-1].text)
        else:
            tid = _make_turn_id("Claude Code", session_id, len(turns), joined)
            turns.append(TurnMessage(role=t, text=joined, turn_id=tid))

    if workspace_cwd:
        project = os.path.basename(workspace_cwd.rstrip("/")) or project
    return project, session_id, workspace_cwd, turns


def _parse_antigravity_transcript(path: str) -> Tuple[str, str, str, List[TurnMessage]]:
    p = Path(path)
    try:
        session_id = p.parents[2].name
    except IndexError:
        session_id = p.stem
    project = f"brain/{session_id[:8]}"
    workspace_cwd = ""
    turns: List[TurnMessage] = []

    raw_lines = _read_tail_lines(path)
    for line in raw_lines:
        if f"-p=\"{INTERNAL_SENTINEL}" in line or f"<!-- {INTERNAL_SENTINEL} -->" in line:
            # Skip single-shot CLI interpreter invocations, but NOT main conversations that merely mention the string in code
            try:
                probe = json.loads(line)
                if probe.get("type") == "USER_INPUT" and INTERNAL_SENTINEL in (probe.get("content") or ""):
                    return project, session_id, workspace_cwd, []
            except Exception:
                pass
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue

        # Try inferring workspace directory from file:// links or Path args
        if not workspace_cwd:
            m_uri = _FILE_URI_RE.search(line)
            if m_uri:
                cand = m_uri.group(1)
                if (
                    "/.gemini/antigravity/builtin/" not in cand
                    and "/.gemini/config/" not in cand
                    and "/.gemini/antigravity/brain/" not in cand
                    and "/.gemini/antigravity/mcp/" not in cand
                ):
                    d = cand if os.path.isdir(cand) else os.path.dirname(cand)
                    if os.path.isdir(d):
                        # Walk up to repo root if nested inside core/ or mcp-app/
                        cur = Path(d)
                        for anc in [cur, *cur.parents]:
                            if (anc / ".git").exists() or (anc / "plugin.json").exists():
                                workspace_cwd = str(anc)
                                break
                        if not workspace_cwd:
                            workspace_cwd = d

        t = obj.get("type")
        if t == "USER_INPUT":
            raw_c = obj.get("content", "")
            if not isinstance(raw_c, str) or not raw_c.strip():
                continue
            m = _USER_REQ_TAG.search(raw_c)
            cleaned = m.group(1).strip() if m else raw_c.strip()
            if cleaned:
                tid = _make_turn_id("Antigravity", session_id, len(turns), cleaned)
                turns.append(TurnMessage(role="user", text=cleaned, turn_id=tid))
        elif t == "PLANNER_RESPONSE":
            raw_c = obj.get("content", "")
            if isinstance(raw_c, str) and raw_c.strip():
                txt = raw_c.strip()
                if turns and turns[-1].role == "assistant":
                    turns[-1].text += "\n\n" + txt
                    turns[-1].turn_id = _make_turn_id("Antigravity", session_id, len(turns) - 1, turns[-1].text)
                else:
                    tid = _make_turn_id("Antigravity", session_id, len(turns), txt)
                    turns.append(TurnMessage(role="assistant", text=txt, turn_id=tid))

    if not workspace_cwd:
        default_scratch = os.path.expanduser("~/.gemini/antigravity/scratch")
        if os.path.isdir(default_scratch):
            workspace_cwd = default_scratch
    else:
        project = os.path.basename(workspace_cwd.rstrip("/")) or project
    return project, session_id, workspace_cwd, turns


def _parse_codex_transcript(path: str) -> Tuple[str, str, str, List[TurnMessage]]:
    session_id = os.path.splitext(os.path.basename(path))[0]
    project = "codex-session"
    workspace_cwd = ""
    turns: List[TurnMessage] = []

    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as fp:
            first_line = fp.readline()
            if first_line:
                first_obj = json.loads(first_line)
                if first_obj.get("type") == "session_meta":
                    payload = first_obj.get("payload") or {}
                    cwd = payload.get("cwd", "")
                    if cwd and os.path.isdir(cwd):
                        workspace_cwd = cwd
                        project = os.path.basename(cwd.rstrip("/")) or cwd
                    sid = payload.get("id")
                    if sid:
                        session_id = sid
    except Exception:
        pass

    for line in _read_tail_lines(path):
        if INTERNAL_SENTINEL in line:
            return project, session_id, workspace_cwd, []
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue
        if obj.get("type") != "response_item":
            continue
        payload = obj.get("payload") or {}
        role = payload.get("role")
        if role not in ("user", "assistant"):
            continue
        content = payload.get("content")
        texts: List[str] = []
        if isinstance(content, str):
            texts.append(content)
        elif isinstance(content, list):
            for blk in content:
                if isinstance(blk, dict) and blk.get("type") in ("input_text", "output_text", "text"):
                    if blk.get("text"):
                        texts.append(blk["text"])
        joined = "\n".join(texts).strip()
        if not joined or joined.startswith("# AGENTS.md") or joined.startswith("<environment_context>"):
            continue
        if turns and turns[-1].role == role:
            turns[-1].text += "\n\n" + joined
            turns[-1].turn_id = _make_turn_id("Codex", session_id, len(turns) - 1, turns[-1].text)
        else:
            tid = _make_turn_id("Codex", session_id, len(turns), joined)
            turns.append(TurnMessage(role=role, text=joined, turn_id=tid))
    return project, session_id, workspace_cwd, turns


def iter_recent_sessions() -> List[Tuple[str, str, float]]:
    home = os.path.expanduser("~")
    sources = [
        ("Claude Code", os.path.join(home, ".claude/projects/*/*.jsonl")),
        (
            "Antigravity",
            os.path.join(home, ".gemini/antigravity/brain/*/.system_generated/logs/transcript.jsonl"),
        ),
        ("Codex", os.path.join(home, ".codex/sessions/*/*/*/*.jsonl")),
    ]
    candidates: List[Tuple[str, str, float]] = []
    for agent_name, pattern in sources:
        matched = []
        for p in glob.glob(pattern):
            try:
                matched.append((agent_name, p, os.path.getmtime(p)))
            except OSError:
                continue
        matched.sort(key=lambda x: x[2], reverse=True)
        candidates.extend(matched[:RECENT_FILES_PER_AGENT])
    candidates.sort(key=lambda x: x[2], reverse=True)
    return candidates


def parse_session_file(agent: str, path: str) -> Tuple[str, str, str, List[TurnMessage]]:
    if agent == "Claude Code":
        return _parse_claude_transcript(path)
    if agent == "Antigravity":
        return _parse_antigravity_transcript(path)
    if agent == "Codex":
        return _parse_codex_transcript(path)
    return "workspace", "unknown", "", []


def scan_recent_english_replies(
    preferred_agent: Optional[str] = None,
    max_age_seconds: float = 86400,
    limit: int = 5,
) -> List[Tuple[TurnMessage, SessionContext]]:
    """
    Scans active Claude Code, Antigravity, and Codex transcripts and returns recent
    English assistant replies (newest first) along with their surrounding SessionContext.
    """
    now = time.time()
    found: List[Tuple[float, TurnMessage, SessionContext]] = []

    for agent, path, mtime in iter_recent_sessions():
        if (now - mtime) > max_age_seconds:
            continue
        if preferred_agent and preferred_agent.lower() not in ("auto", "all", ""):
            if agent.lower() != preferred_agent.lower():
                continue
        project, session_id, cwd, turns = parse_session_file(agent, path)
        if not turns:
            continue

        # Check the last 3 assistant turns in this session
        checked = 0
        for idx in range(len(turns) - 1, -1, -1):
            t = turns[idx]
            if t.role != "assistant":
                continue
            checked += 1
            if needs_korean_interpretation(t.text):
                ctx = SessionContext(
                    agent=agent,
                    project=project,
                    session_id=session_id,
                    workspace_cwd=cwd,
                    matched_exact=True,
                    recent_turns=turns[max(0, idx - 3) : idx],
                    updated_at=mtime - (checked * 0.01),
                )
                found.append((ctx.updated_at, t, ctx))
            if checked >= 3:
                break

    found.sort(key=lambda x: x[0], reverse=True)
    return [(turn, ctx) for _, turn, ctx in found[:limit]]


def resolve_context_for_selection(
    selected_text: str, max_turns: int = 4, preferred_agent: Optional[str] = None
) -> SessionContext:
    cleaned = clean_terminal_selection(selected_text)
    norm_sel = _norm_for_match(cleaned)
    probes: List[str] = []
    if len(norm_sel) >= 24:
        probes.append(norm_sel[:80])
        mid = len(norm_sel) // 2
        probes.append(norm_sel[max(0, mid - 40) : mid + 40])
    elif len(norm_sel) >= 10:
        probes.append(norm_sel)

    fallback_ctx: Optional[SessionContext] = None
    for agent, path, mtime in iter_recent_sessions():
        if preferred_agent and preferred_agent.lower() not in ("auto", "all", ""):
            if agent.lower() != preferred_agent.lower():
                continue
        project, session_id, cwd, turns = parse_session_file(agent, path)
        if not turns:
            continue
        if fallback_ctx is None and (time.time() - mtime) < 7200:
            fallback_ctx = SessionContext(
                agent=agent,
                project=project,
                session_id=session_id,
                workspace_cwd=cwd,
                matched_exact=False,
                recent_turns=turns[-max_turns:],
                updated_at=mtime,
            )
        if probes:
            for idx in range(len(turns) - 1, -1, -1):
                if any(p in _norm_for_match(turns[idx].text) for p in probes):
                    return SessionContext(
                        agent=agent,
                        project=project,
                        session_id=session_id,
                        workspace_cwd=cwd,
                        matched_exact=True,
                        recent_turns=turns[max(0, idx - max_turns) : idx],
                        updated_at=mtime,
                    )

    if fallback_ctx is not None:
        return fallback_ctx
    return SessionContext(
        agent=preferred_agent or "General Coding",
        project="workspace",
        session_id="none",
        workspace_cwd=os.getcwd(),
        matched_exact=False,
        recent_turns=[],
        updated_at=time.time(),
    )


def get_latest_agent_reply(
    preferred_agent: Optional[str] = None, english_only: bool = False
) -> Optional[Tuple[TurnMessage, SessionContext]]:
    if english_only:
        eng = scan_recent_english_replies(preferred_agent=preferred_agent, limit=1)
        if eng:
            return eng[0]
    for agent, path, mtime in iter_recent_sessions():
        if preferred_agent and preferred_agent.lower() not in ("auto", "all", ""):
            if agent.lower() != preferred_agent.lower():
                continue
        project, session_id, cwd, turns = parse_session_file(agent, path)
        for idx in range(len(turns) - 1, -1, -1):
            if turns[idx].role == "assistant" and turns[idx].text.strip():
                ctx = SessionContext(
                    agent=agent,
                    project=project,
                    session_id=session_id,
                    workspace_cwd=cwd,
                    matched_exact=True,
                    recent_turns=turns[max(0, idx - 3) : idx],
                    updated_at=mtime,
                )
                return turns[idx], ctx
    return None
