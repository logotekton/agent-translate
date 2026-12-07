#!/usr/bin/env python3
"""
Agentic Live Interpreter & Sidekick Engine.

Reimagines DeepL for AI Coding Agents (Claude Code, Antigravity, Codex):
1. Autonomously investigates the active workspace files/symbols + preceding session turns.
2. Produces an executive Korean briefing (Headline + 3-bullet TL;DR + Decision/Action Point +
   Suggested Replies + Grounded Full Markdown Translation + Code Context Notes).
3. Powers interactive Sidekick Q&A on any card (0 main-session tokens spent!).
4. Uses zero-config authenticated agent runtimes (Codex ephemeral read-only agent,
   Antigravity Hydrogen Low, Claude Haiku read-only, or Gemini Flash-Lite tool-calling API).
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass, asdict, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from .session_context import (
    INTERNAL_SENTINEL,
    SessionContext,
    TurnMessage,
    clean_terminal_selection,
    get_latest_agent_reply,
    needs_korean_interpretation,
    resolve_context_for_selection,
    scan_recent_english_replies,
)
from .workspace_scout import (
    InspectedSnippet,
    read_file_window,
    scout_context_for_text,
    search_workspace_symbol,
)

CONFIG_DIR = Path(os.path.expanduser("~/.config/agent-translate"))
CONFIG_PATH = CONFIG_DIR / "config.json"
CARDS_PATH = CONFIG_DIR / "cards.json"
WATCHER_STATE_PATH = CONFIG_DIR / "watcher_state.json"
MAX_CARDS = 25

# Strict JSON Schema compatible with OpenAI/Codex Structured Outputs, Claude, and Gemini
INTERPRETATION_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": [
        "headline",
        "tldr",
        "decision_status",
        "action_needed",
        "suggested_replies",
        "translated_markdown",
        "context_notes",
        "extra_inspected_files",
    ],
    "properties": {
        "headline": {
            "type": "string",
            "description": "한눈에 들어오는 한국어 핵심 제목 (45자 이내)",
        },
        "tldr": {
            "type": "array",
            "items": {"type": "string"},
            "description": "바쁜 개발자를 위한 핵심 요약 불릿 (2~3개, 간결한 한국어 개조식)",
        },
        "decision_status": {
            "type": "string",
            "enum": ["none", "confirm", "choice", "warning"],
            "description": "none=단순 완료/설명, confirm=실행 승인 대기, choice=선택지 질문 대기, warning=주의/위험 작업 포함",
        },
        "action_needed": {
            "type": "string",
            "description": "사용자가 지금 결정하거나 확인해야 할 구체적 행동 1문장 (없으면 '별도 조치 불필요 — 안내/작업 완료 보고입니다.')",
        },
        "suggested_replies": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["label", "prompt"],
                "properties": {
                    "label": {"type": "string"},
                    "prompt": {"type": "string"},
                },
            },
            "description": "사용자가 메인 에이전트에게 바로 복사해 답할 수 있는 추천 응답 2개",
        },
        "translated_markdown": {
            "type": "string",
            "description": "코드 블록(```...```), 인라인 코드(`...`), 경로, 플래그는 100% 원문 유지하고, 프로젝트 파일 맥락을 반영해 자연스러운 한국어 실무 용어로 번역한 전문 마크다운",
        },
        "context_notes": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["term", "meaning"],
                "properties": {
                    "term": {"type": "string"},
                    "meaning": {"type": "string"},
                },
            },
            "description": "원문 속 모호한 지시어/심볼/파일이 실제 코드베이스에서 무엇을 뜻하는지 짚어주는 맥락 해설 (1~3개)",
        },
        "extra_inspected_files": {
            "type": "array",
            "items": {"type": "string"},
            "description": "통역 과정에서 에이전트가 추가로 확인한 프로젝트 파일 경로 목록",
        },
    },
}

QA_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["answer_markdown", "inspected_files"],
    "properties": {
        "answer_markdown": {
            "type": "string",
            "description": "코드베이스와 대화 맥락에 기반해 명확하고 친절하게 답하는 한국어 마크다운",
        },
        "inspected_files": {
            "type": "array",
            "items": {"type": "string"},
        },
    },
}

DEFAULT_CONFIG = {
    "target_lang": "ko",
    "runtime": "auto",  # "auto" | "gemini" | "codex" | "agy" | "claude"
    "gemini_model": "gemini-2.5-flash-lite",
    "gemini_api_key": "",
    "auto_watch": True,
    "watch_interval_sec": 2.5,
}


def load_config() -> dict:
    cfg = dict(DEFAULT_CONFIG)
    if CONFIG_PATH.exists():
        try:
            loaded = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                cfg.update(loaded)
        except Exception:
            pass
    return cfg


def save_config(updates: dict) -> dict:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    cfg = load_config()
    for k, v in updates.items():
        if v is not None:
            cfg[k] = v
    tmp = CONFIG_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    os.chmod(tmp, 0o600)
    tmp.replace(CONFIG_PATH)
    return cfg


def resolve_gemini_api_key(cfg: Optional[dict] = None) -> str:
    cfg = cfg or load_config()
    return (
        str(cfg.get("gemini_api_key") or "").strip()
        or os.environ.get("GEMINI_API_KEY", "").strip()
        or os.environ.get("GOOGLE_API_KEY", "").strip()
    )


@dataclass
class InterpretationCard:
    id: str
    turn_id: str
    agent: str
    project: str
    workspace_cwd: str
    source_text: str
    headline: str
    tldr: List[str]
    decision_status: str  # "none" | "confirm" | "choice" | "warning"
    action_needed: str
    suggested_replies: List[Dict[str, str]]
    translated_markdown: str
    context_notes: List[Dict[str, str]]
    inspected_files: List[str]
    qa_thread: List[Dict[str, Any]] = field(default_factory=list)
    engine_used: str = ""
    latency_ms: int = 0
    created_at: float = 0.0

    def to_dict(self) -> dict:
        return asdict(self)


def load_cards(limit: int = MAX_CARDS) -> List[dict]:
    if not CARDS_PATH.exists():
        return []
    try:
        items = json.loads(CARDS_PATH.read_text(encoding="utf-8"))
        return items[:limit] if isinstance(items, list) else []
    except Exception:
        return []


def save_card(card: InterpretationCard) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    items = load_cards(MAX_CARDS)
    # Preserve existing qa_thread if updating same id
    for existing in items:
        if existing.get("id") == card.id and existing.get("qa_thread") and not card.qa_thread:
            card.qa_thread = existing["qa_thread"]
    items = [it for it in items if it.get("id") != card.id]
    items.insert(0, card.to_dict())
    items = items[:MAX_CARDS]
    tmp = CARDS_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(CARDS_PATH)


def update_card_dict(updated: dict) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    items = load_cards(MAX_CARDS)
    replaced = False
    for idx, it in enumerate(items):
        if it.get("id") == updated.get("id"):
            items[idx] = updated
            replaced = True
            break
    if not replaced:
        items.insert(0, updated)
    tmp = CARDS_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(items[:MAX_CARDS], ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(CARDS_PATH)


def _format_scouted_snippets(snippets: List[InspectedSnippet]) -> str:
    if not snippets:
        return "(직접 언급된 로컬 코드 파일 없음)"
    blocks = []
    for s in snippets:
        blocks.append(f"--- File: {s.rel_path} ({s.line_range}, {s.reason}) ---\n{s.snippet}")
    return "\n\n".join(blocks)


def _build_interpreter_prompt(
    english_text: str,
    ctx: SessionContext,
    scouted: List[InspectedSnippet],
) -> str:
    return (
        f"<!-- {INTERNAL_SENTINEL} -->\n"
        "당신은 AI 코딩 에이전트(Claude Code, Google Antigravity, OpenAI Codex) 옆에서 실시간으로 동작하는 "
        "**Agentic 한국어 통역 사이드킥**입니다.\n\n"
        "단순 1:1 문장 직역기가 아닙니다. 반드시 아래 <session_context>와 <workspace_code_snippets>를 근거로 삼아 "
        "원문 속 모호한 대명사('it', 'the handler', 'this config', 'that hook')가 실제 프로젝트의 어떤 파일·역할을 가리키는지 "
        "정확히 풀어서 한국어 개발자에게 브리핑하고 통역하세요.\n"
        "(필요 시 읽기 전용 파일 도구가 있다면 추가로 프로젝트 파일을 조회해도 좋지만, 이미 <workspace_code_snippets>만으로 충분하면 즉시 응답해 속도를 높이세요!)\n\n"
        "필수 규칙:\n"
        "1. `translated_markdown`에서 코드 블록(```...```), 인라인 코드(`...`), 파일 경로, CLI 플래그, 함수/변수명은 절대 번역하거나 훼손하지 마세요.\n"
        "2. 억지 번역투 대신 실무 한국어 개발 용어(레이스 컨디션, 컨텍스트 윈도우, 멱등성, 훅, 워크트리 등)로 매끄럽게 작성하세요.\n"
        "3. 에이전트가 사용자의 결정/승인/선택을 기다리고 있는지 `decision_status`와 `action_needed`에 명확히 판별하세요.\n\n"
        f"<session_context>\n{ctx.format_for_prompt()}\n</session_context>\n\n"
        f"<workspace_code_snippets>\n{_format_scouted_snippets(scouted)}\n</workspace_code_snippets>\n\n"
        f"<english_agent_reply>\n{english_text}\n</english_agent_reply>"
    )


def _find_bin(name: str) -> Optional[str]:
    found = shutil.which(name)
    if found:
        return found
    home = os.path.expanduser("~")
    extra_dirs = [
        f"{home}/.local/bin",
        "/opt/homebrew/bin",
        "/usr/local/bin",
    ]
    # Also check nvm node bins for claude / codex
    nvm_root = Path(f"{home}/.nvm/versions/node")
    if nvm_root.is_dir():
        for vdir in sorted(nvm_root.iterdir(), reverse=True):
            extra_dirs.append(str(vdir / "bin"))
    for d in extra_dirs:
        cand = os.path.join(d, name)
        if os.path.isfile(cand) and os.access(cand, os.X_OK):
            return cand
    return None


# MARK: - Runtime 1: Gemini Tool-Calling Agent (Fastest ~0.9s when API key set)
def _run_gemini_agent(
    prompt: str,
    schema: Dict[str, Any],
    workspace_cwd: str,
    api_key: str,
    model: str,
) -> tuple[dict, List[str]]:
    extra_files: List[str] = []
    tools_decl = [
        {
            "functionDeclarations": [
                {
                    "name": "read_workspace_file",
                    "description": "Read lines around a line number in a workspace source file to clarify code context.",
                    "parameters": {
                        "type": "OBJECT",
                        "properties": {
                            "path": {"type": "STRING"},
                            "line": {"type": "INTEGER"},
                        },
                        "required": ["path"],
                    },
                },
                {
                    "name": "search_workspace_symbol",
                    "description": "Search for a function, class, or identifier across workspace files.",
                    "parameters": {
                        "type": "OBJECT",
                        "properties": {"symbol": {"type": "STRING"}},
                        "required": ["symbol"],
                    },
                },
            ]
        }
    ]

    contents: List[Dict[str, Any]] = [{"role": "user", "parts": [{"text": prompt}]}]
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{urllib.parse.quote(model)}:generateContent?key={urllib.parse.quote(api_key)}"
    )

    # Allow up to 2 autonomous tool-calling rounds, then request structured JSON
    for round_idx in range(3):
        is_final = round_idx == 2
        gen_cfg: Dict[str, Any] = {"temperature": 0.15, "maxOutputTokens": 4096}
        if "2.5-flash" in model:
            gen_cfg["thinkingConfig"] = {"thinkingBudget": 0}

        body: Dict[str, Any] = {
            "contents": contents,
            "generationConfig": gen_cfg,
        }
        if not is_final and workspace_cwd and os.path.isdir(workspace_cwd):
            body["tools"] = tools_decl
        else:
            gen_cfg["responseMimeType"] = "application/json"

        req = urllib.request.Request(
            url,
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=25) as resp:
            data = json.loads(resp.read().decode("utf-8"))

        cand_content = ((data.get("candidates") or [{}])[0].get("content")) or {}
        parts = cand_content.get("parts") or []
        fn_calls = [p["functionCall"] for p in parts if "functionCall" in p]

        if not fn_calls:
            # If we weren't in JSON mode yet, parse JSON from text or make one structured call
            raw_txt = "".join(p.get("text", "") for p in parts if not p.get("thought")).strip()
            parsed = _extract_json_object(raw_txt)
            if parsed is not None:
                return parsed, extra_files
            # Force final structured JSON step
            contents.append(
                {
                    "role": "user",
                    "parts": [
                        {
                            "text": f"이제 다음 JSON 스키마에 정확히 맞춰 순수 JSON 객체만 출력하세요:\n{json.dumps(schema, ensure_ascii=False)}"
                        }
                    ],
                }
            )
            is_final = True
            continue

        contents.append(cand_content)
        fn_responses = []
        for fc in fn_calls:
            fname = fc.get("name")
            fargs = fc.get("args") or {}
            tool_out = "not found"
            if fname == "read_workspace_file":
                win = read_file_window(
                    workspace_cwd,
                    str(fargs.get("path", "")),
                    center_line=int(fargs.get("line") or 1),
                    window=36,
                )
                if win:
                    extra_files.append(f"{win[0]} ({win[1]})")
                    tool_out = f"{win[0]} ({win[1]}):\n{win[2]}"
            elif fname == "search_workspace_symbol":
                hits = search_workspace_symbol(workspace_cwd, str(fargs.get("symbol", "")), max_hits=2)
                if hits:
                    for h in hits:
                        extra_files.append(f"{h.rel_path} ({h.line_range})")
                    tool_out = "\n\n".join(f"{h.rel_path} ({h.line_range}):\n{h.snippet}" for h in hits)
            fn_responses.append(
                {"functionResponse": {"name": fname, "response": {"result": tool_out}}}
            )
        contents.append({"role": "user", "parts": fn_responses})

    raise RuntimeError("Gemini agent did not produce valid structured JSON")


# MARK: - Runtime 2: Codex Ephemeral Read-Only Sandbox Agent (Zero API Key!)
def _run_codex_ephemeral_agent(
    prompt: str, schema: Dict[str, Any], workspace_cwd: str
) -> dict:
    codex_bin = _find_bin("codex")
    if not codex_bin:
        raise RuntimeError("codex CLI not found")

    with tempfile.TemporaryDirectory(prefix="agent_interp_") as tmpdir:
        schema_path = os.path.join(tmpdir, "schema.json")
        out_path = os.path.join(tmpdir, "out.json")
        Path(schema_path).write_text(json.dumps(schema, ensure_ascii=False), encoding="utf-8")

        cmd = [
            codex_bin,
            "exec",
            "--ephemeral",
            "--ignore-user-config",
            "--skip-git-repo-check",
            "-c",
            'model_reasoning_effort="low"',
            "-s",
            "read-only",
            "--output-schema",
            schema_path,
            "-o",
            out_path,
        ]
        if workspace_cwd and os.path.isdir(workspace_cwd):
            cmd.extend(["-C", workspace_cwd])
        cmd.append("-")

        proc = subprocess.run(
            cmd,
            input=prompt,
            capture_output=True,
            text=True,
            timeout=45,
        )
        if os.path.exists(out_path):
            raw = Path(out_path).read_text(encoding="utf-8").strip()
            parsed = _extract_json_object(raw)
            if parsed:
                return parsed
        raise RuntimeError(f"codex exec failed: {proc.stderr[:300] or proc.stdout[:300]}")


# MARK: - Runtime 3: Antigravity Hydrogen Low Agent (Zero API Key!)
def _run_agy_hydrogen_agent(
    prompt: str, schema: Dict[str, Any], workspace_cwd: str
) -> dict:
    agy_bin = _find_bin("agy")
    if not agy_bin:
        raise RuntimeError("agy CLI not found")

    full_prompt = (
        f"{prompt}\n\n"
        f"반드시 다음 JSON 스키마를 만족하는 순수 JSON 객체만 출력하세요:\n"
        f"{json.dumps(schema, ensure_ascii=False)}"
    )
    cmd = [
        agy_bin,
        "--model",
        "Gemini 4 Hydrogen (Low)",
        "--disable-slash-commands",
        "--json-schema",
        json.dumps(schema),
        f"-p={full_prompt}",
    ]
    if workspace_cwd and os.path.isdir(workspace_cwd):
        cmd.extend(["--add-dir", workspace_cwd])

    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=45)
    parsed = _extract_json_object(proc.stdout)
    if parsed:
        return parsed
    raise RuntimeError(f"agy hydrogen failed: {proc.stderr[:300] or proc.stdout[:300]}")


# MARK: - Runtime 4: Claude Haiku Read-Only Agent (Zero API Key when Claude logged in!)
def _run_claude_haiku_agent(
    prompt: str, schema: Dict[str, Any], workspace_cwd: str
) -> dict:
    claude_bin = _find_bin("claude")
    if not claude_bin:
        raise RuntimeError("claude CLI not found")

    cmd = [
        claude_bin,
        "-p",
        "--no-session-persistence",
        "--model",
        "haiku",
        "--tools",
        "Read,Grep,Glob",
        "--output-format",
        "json",
        "--json-schema",
        json.dumps(schema),
    ]
    if workspace_cwd and os.path.isdir(workspace_cwd):
        cmd.extend(["--add-dir", workspace_cwd])

    proc = subprocess.run(cmd, input=prompt, capture_output=True, text=True, timeout=40)
    if proc.returncode == 0 and proc.stdout.strip():
        outer = _extract_json_object(proc.stdout)
        if outer:
            if "structured_output" in outer and isinstance(outer["structured_output"], dict):
                return outer["structured_output"]
            if "result" in outer:
                inner = (
                    outer["result"]
                    if isinstance(outer["result"], dict)
                    else _extract_json_object(str(outer["result"]))
                )
                if inner:
                    return inner
            return outer
    raise RuntimeError(f"claude haiku failed: {proc.stderr[:250] or proc.stdout[:250]}")


def _extract_json_object(raw: str) -> Optional[dict]:
    if not raw:
        return None
    txt = raw.strip()
    if txt.startswith("```"):
        txt = txt.strip("`")
        if txt.startswith("json"):
            txt = txt[4:].strip()
    try:
        obj = json.loads(txt)
        if isinstance(obj, dict):
            return obj
    except Exception:
        pass
    start = txt.find("{")
    end = txt.rfind("}")
    if start != -1 and end > start:
        try:
            obj = json.loads(txt[start : end + 1])
            if isinstance(obj, dict):
                return obj
        except Exception:
            return None
    return None


def _execute_structured_agent(
    prompt: str,
    schema: Dict[str, Any],
    workspace_cwd: str,
    cfg: dict,
) -> tuple[dict, str, List[str]]:
    pref = cfg.get("runtime", "auto")
    api_key = resolve_gemini_api_key(cfg)
    gemini_model = cfg.get("gemini_model", "gemini-2.5-flash-lite")

    errors: List[str] = []

    order: List[str] = []
    if pref != "auto":
        order.append(pref)
    else:
        if api_key:
            order.append("gemini")
        order.extend(["codex", "agy", "claude"])

    for backend in order:
        try:
            if backend == "gemini" and api_key:
                full_p = (
                    f"{prompt}\n\n출력 JSON 스키마:\n{json.dumps(schema, ensure_ascii=False)}"
                )
                parsed, extra = _run_gemini_agent(
                    full_p, schema, workspace_cwd, api_key, gemini_model
                )
                return parsed, f"⚡ Gemini ({gemini_model})", extra

            if backend == "codex":
                parsed = _run_codex_ephemeral_agent(prompt, schema, workspace_cwd)
                return parsed, "🤖 Codex Read-Only Agent", []

            if backend == "agy":
                parsed = _run_agy_hydrogen_agent(prompt, schema, workspace_cwd)
                return parsed, "🚀 Antigravity Hydrogen Agent", []

            if backend == "claude":
                parsed = _run_claude_haiku_agent(prompt, schema, workspace_cwd)
                return parsed, "🟣 Claude Haiku Agent", []
        except Exception as exc:
            errors.append(f"{backend}: {exc}")

    raise RuntimeError("사용 가능한 에이전트 런타임 호출 실패: " + " | ".join(errors))


# MARK: - Public API 1: Interpret an English Reply into an Agentic Card
def interpret_reply(
    raw_text: str,
    preferred_agent: Optional[str] = None,
    explicit_ctx: Optional[SessionContext] = None,
    turn_id: Optional[str] = None,
    force_refresh: bool = False,
) -> InterpretationCard:
    t0 = time.time()
    cleaned = clean_terminal_selection(raw_text)
    if not cleaned:
        raise ValueError("통역할 영어 답변 텍스트가 비어 있습니다.")

    ctx = explicit_ctx or resolve_context_for_selection(cleaned, preferred_agent=preferred_agent)
    card_id = turn_id or hashlib.sha1(f"{ctx.agent}:{ctx.session_id}:{cleaned[:240]}".encode("utf-8")).hexdigest()[:14]

    if not force_refresh:
        for existing in load_cards(MAX_CARDS):
            if existing.get("id") == card_id:
                return InterpretationCard(**existing)

    # 1. Autonomous workspace scout
    recent_user_text = "\n".join(t.text for t in ctx.recent_turns if t.role == "user")
    scouted = scout_context_for_text(ctx.workspace_cwd, cleaned, extra_hint_text=recent_user_text)
    inspected_labels = [f"{s.rel_path} ({s.line_range})" for s in scouted]

    # 2. Run real read-only Interpreter Agent
    cfg = load_config()
    prompt = _build_interpreter_prompt(cleaned, ctx, scouted)
    parsed, engine_label, extra_files = _execute_structured_agent(
        prompt, INTERPRETATION_SCHEMA, ctx.workspace_cwd, cfg
    )

    for ef in list(parsed.get("extra_inspected_files") or []) + extra_files:
        if ef and ef not in inspected_labels:
            inspected_labels.append(ef)

    card = InterpretationCard(
        id=card_id,
        turn_id=card_id,
        agent=ctx.agent,
        project=ctx.project,
        workspace_cwd=ctx.workspace_cwd,
        source_text=cleaned,
        headline=str(parsed.get("headline") or "에이전트 영어 답변 통역"),
        tldr=list(parsed.get("tldr") or []),
        decision_status=str(parsed.get("decision_status") or "none"),
        action_needed=str(parsed.get("action_needed") or "별도 조치 불필요"),
        suggested_replies=list(parsed.get("suggested_replies") or []),
        translated_markdown=str(parsed.get("translated_markdown") or ""),
        context_notes=list(parsed.get("context_notes") or []),
        inspected_files=inspected_labels,
        qa_thread=[],
        engine_used=engine_label,
        latency_ms=int((time.time() - t0) * 1000),
        created_at=time.time(),
    )
    save_card(card)
    return card


# MARK: - Public API 2: Auto-Sync Active Sessions (Zero-Drag Live Mode!)
def sync_live_english_replies(
    preferred_agent: Optional[str] = None, max_new: int = 1
) -> List[dict]:
    """
    Checks active Claude Code, Antigravity, and Codex transcripts for any new
    English assistant reply that hasn't been interpreted yet, interprets it automatically,
    and returns the updated card list.
    """
    existing_cards = load_cards(MAX_CARDS)
    known_ids = {c.get("id") for c in existing_cards}

    candidates = scan_recent_english_replies(preferred_agent=preferred_agent, limit=4)
    processed = 0
    for turn, ctx in candidates:
        if turn.turn_id in known_ids:
            continue
        interpret_reply(
            raw_text=turn.text,
            explicit_ctx=ctx,
            turn_id=turn.turn_id,
        )
        known_ids.add(turn.turn_id)
        processed += 1
        if processed >= max_new:
            break

    return load_cards(MAX_CARDS)


# MARK: - Public API 3: Mini Sidekick Follow-up Q&A on a Card
PRESET_QUESTIONS = {
    "easy": "이 답변의 기술적인 내용을 핵심 비유와 함께 아주 쉽게 풀어서 설명해줘. 왜 이런 작업이나 설명을 한 건지 배경도 짚어줘.",
    "risk": "이 영어 답변에서 제안하거나 수행한 작업에 숨어 있는 잠재적 부작용, 깨질 수 있는 기존 코드, 또는 내가 꼭 검증해야 할 리스크가 있는지 실제 프로젝트 파일을 대조해서 짚어줘.",
    "reply": "이 상황에서 내가 메인 코딩 에이전트에게 이어서 지시할 수 있는 가장 똑똑한 후속 프롬프트 선택지 3가지를 상황별(승인/보완요청/검증요청)로 작성해줘.",
}


def ask_sidekick(card_id: str, question: str) -> dict:
    cards = load_cards(MAX_CARDS)
    target = next((c for c in cards if c.get("id") == card_id), None)
    if not target:
        if cards:
            target = cards[0]
        else:
            raise ValueError("질문할 대상 통역 카드가 없습니다.")

    actual_q = PRESET_QUESTIONS.get(question.strip().lower(), question.strip())
    display_q = {
        "easy": "🍼 쉽게 풀어서 설명해줘",
        "risk": "⚠️ 숨은 리스크/부작용 체크해줘",
        "reply": "✍️ 어떻게 답하면 좋을지 추천해줘",
    }.get(question.strip().lower(), question.strip())

    cwd = target.get("workspace_cwd") or ""
    scouted = scout_context_for_text(cwd, actual_q, extra_hint_text=target.get("source_text", ""))
    prior_qa = "\n".join(
        f"Q: {item.get('question')}\nA: {item.get('answer')}"
        for item in (target.get("qa_thread") or [])[-3:]
    )

    prompt = (
        f"<!-- {INTERNAL_SENTINEL} -->\n"
        "당신은 코딩 에이전트의 영어 답변을 해설하고 코드베이스를 함께 점검해 주는 **미니 사이드킥 에이전트**입니다.\n"
        "메인 코딩 에이전트의 토큰을 아끼기 위해 사용자가 사이드 패널에서 당신에게 후속 질문을 했습니다.\n"
        "아래 원문 답변, 통역 요약, 그리고 실제 프로젝트 코드 스니펫을 바탕으로 핵심만 명쾌하게 한국어 마크다운으로 답하세요.\n\n"
        f"[대상 에이전트]: {target.get('agent')} · {target.get('project')} ({cwd})\n"
        f"[영어 원문 답변]:\n{target.get('source_text')}\n\n"
        f"[기존 한글 통역]:\n{target.get('translated_markdown')}\n\n"
        f"[관련 프로젝트 코드 스니펫]:\n{_format_scouted_snippets(scouted)}\n\n"
        f"[이전 사이드킥 문답]:\n{prior_qa or '(없음)'}\n\n"
        f"[사용자의 질문]:\n{actual_q}"
    )

    cfg = load_config()
    parsed, engine_label, extra_files = _execute_structured_agent(prompt, QA_SCHEMA, cwd, cfg)

    inspected = [f"{s.rel_path} ({s.line_range})" for s in scouted]
    for ef in list(parsed.get("inspected_files") or []) + extra_files:
        if ef and ef not in inspected:
            inspected.append(ef)

    qa_entry = {
        "question": display_q,
        "answer": str(parsed.get("answer_markdown") or ""),
        "inspected_files": inspected,
        "engine_used": engine_label,
        "created_at": time.time(),
    }
    target.setdefault("qa_thread", []).append(qa_entry)
    update_card_dict(target)
    return target
