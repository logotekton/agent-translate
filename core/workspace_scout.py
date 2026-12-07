#!/usr/bin/env python3
"""
Autonomous Workspace Context Scout & Read-Only Tool Executor.

Inspects files, line ranges, and symbols referenced in an English coding-agent reply
(or during interactive Sidekick Q&A) so the Interpreter Agent understands what
ambiguous code terms ("the handler", "this lock", "config.toml") actually refer to
in the user's real codebase.
"""

from __future__ import annotations

import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Tuple

SKIP_DIRS = {
    ".git",
    "node_modules",
    "__pycache__",
    ".venv",
    "venv",
    "dist",
    "build",
    ".next",
    "target",
}

# Matches path-like references such as `src/auth/login.ts:42`, `core/translator.py`, `package.json`
_PATH_CANDIDATE_RE = re.compile(
    r"(?:`|[\s(]|file://)([A-Za-z0-9_./-]+\.[A-Za-z0-9]{1,8})(?::(\d+))?"
)
# Matches camelCase / snake_case / PascalCase code identifiers inside backticks
_SYMBOL_CANDIDATE_RE = re.compile(r"`([A-Za-z_][A-Za-z0-9_]{3,48})(?:\(\))?`")


@dataclass
class InspectedSnippet:
    rel_path: str
    line_range: str
    reason: str
    snippet: str


def safe_resolve_in_workspace(workspace_cwd: str, raw_path: str) -> Optional[Path]:
    if not workspace_cwd or not os.path.isdir(workspace_cwd):
        return None
    root = Path(workspace_cwd).resolve()
    cleaned = raw_path.strip().lstrip("`'\"(").rstrip("`'\"):,.")
    if not cleaned or cleaned.startswith("http"):
        return None

    # Absolute path inside workspace
    cand = Path(cleaned)
    if cand.is_absolute():
        try:
            resolved = cand.resolve()
            if str(resolved).startswith(str(root)) and resolved.is_file():
                return resolved
        except OSError:
            return None
        return None

    # Direct relative path
    direct = (root / cleaned).resolve()
    try:
        if str(direct).startswith(str(root)) and direct.is_file():
            return direct
    except OSError:
        pass

    # Basename search (bounded depth)
    basename = os.path.basename(cleaned)
    if not basename or len(basename) < 3:
        return None
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        rel_depth = Path(dirpath).relative_to(root).parts
        if len(rel_depth) > 4:
            dirnames[:] = []
            continue
        if basename in filenames:
            hit = Path(dirpath) / basename
            if cleaned in str(hit):
                return hit.resolve()
    return None


def read_file_window(
    workspace_cwd: str, rel_or_abs_path: str, center_line: int = 1, window: int = 35
) -> Optional[Tuple[str, str, str]]:
    resolved = safe_resolve_in_workspace(workspace_cwd, rel_or_abs_path)
    if not resolved:
        return None
    root = Path(workspace_cwd).resolve()
    try:
        rel_label = str(resolved.relative_to(root))
    except ValueError:
        rel_label = resolved.name

    try:
        if resolved.stat().st_size > 512 * 1024:
            return None
        lines = resolved.read_text(encoding="utf-8", errors="ignore").splitlines()
    except OSError:
        return None

    if not lines:
        return None
    start = max(1, center_line - window // 2) if center_line > 1 else 1
    end = min(len(lines), start + window - 1)
    numbered = "\n".join(f"{i}: {lines[i - 1][:160]}" for i in range(start, end + 1))
    return rel_label, f"L{start}-L{end}", numbered


def search_workspace_symbol(
    workspace_cwd: str, symbol: str, max_hits: int = 2
) -> List[InspectedSnippet]:
    if not workspace_cwd or not os.path.isdir(workspace_cwd):
        return []
    if not re.match(r"^[A-Za-z_][A-Za-z0-9_]{3,48}$", symbol):
        return []

    root = Path(workspace_cwd).resolve()
    results: List[InspectedSnippet] = []

    # Try ripgrep first if available for ~5ms speed, else fast Python walk
    try:
        rg = subprocess.run(
            [
                "rg",
                "-n",
                "--max-count",
                "1",
                "--max-filesize",
                "200K",
                "-F",
                symbol,
                str(root),
            ],
            capture_output=True,
            text=True,
            timeout=1.2,
        )
        if rg.returncode == 0 and rg.stdout.strip():
            for line in rg.stdout.strip().splitlines()[:max_hits]:
                parts = line.split(":", 2)
                if len(parts) >= 2:
                    fpath, lno_str = parts[0], parts[1]
                    if any(skip in Path(fpath).parts for skip in SKIP_DIRS):
                        continue
                    lno = int(lno_str) if lno_str.isdigit() else 1
                    win = read_file_window(workspace_cwd, fpath, center_line=lno, window=24)
                    if win:
                        results.append(
                            InspectedSnippet(
                                rel_path=win[0],
                                line_range=win[1],
                                reason=f"symbol `{symbol}`",
                                snippet=win[2],
                            )
                        )
            return results
    except Exception:
        pass

    # Fallback pure-Python scan
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        if len(Path(dirpath).relative_to(root).parts) > 3:
            dirnames[:] = []
            continue
        for fname in filenames:
            if not fname.endswith((".py", ".ts", ".tsx", ".js", ".mjs", ".swift", ".go", ".rs", ".md", ".json")):
                continue
            fpath = Path(dirpath) / fname
            try:
                if fpath.stat().st_size > 200 * 1024:
                    continue
                txt = fpath.read_text(encoding="utf-8", errors="ignore")
                idx = txt.find(symbol)
                if idx != -1:
                    line_no = txt[:idx].count("\n") + 1
                    win = read_file_window(workspace_cwd, str(fpath), center_line=line_no, window=24)
                    if win:
                        results.append(
                            InspectedSnippet(
                                rel_path=win[0],
                                line_range=win[1],
                                reason=f"symbol `{symbol}`",
                                snippet=win[2],
                            )
                        )
                        if len(results) >= max_hits:
                            return results
            except OSError:
                continue
    return results


def scout_context_for_text(
    workspace_cwd: str, english_text: str, extra_hint_text: str = "", max_snippets: int = 4
) -> List[InspectedSnippet]:
    """
    Autonomously inspects referenced files and symbols in `workspace_cwd` before
    and during interpretation so the agent grounds every code reference in reality.
    """
    if not workspace_cwd or not os.path.isdir(workspace_cwd):
        return []

    combined = f"{english_text}\n{extra_hint_text}"
    seen_files = set()
    snippets: List[InspectedSnippet] = []

    # 1. Inspect explicitly mentioned file paths
    for match in _PATH_CANDIDATE_RE.finditer(combined):
        raw_p = match.group(1)
        line_str = match.group(2)
        center = int(line_str) if line_str and line_str.isdigit() else 1
        win = read_file_window(workspace_cwd, raw_p, center_line=center, window=32)
        if win and win[0] not in seen_files:
            seen_files.add(win[0])
            snippets.append(
                InspectedSnippet(
                    rel_path=win[0],
                    line_range=win[1],
                    reason=f"referenced `{raw_p}`",
                    snippet=win[2],
                )
            )
            if len(snippets) >= max_snippets:
                return snippets

    # 2. Inspect backticked symbols (`functionName`, `ClassName`) if slots remain
    checked_syms = set()
    for sm in _SYMBOL_CANDIDATE_RE.finditer(english_text):
        sym = sm.group(1)
        if sym in checked_syms or sym.lower() in ("true", "false", "null", "none", "bash", "json"):
            continue
        checked_syms.add(sym)
        for hit in search_workspace_symbol(workspace_cwd, sym, max_hits=1):
            if hit.rel_path not in seen_files:
                seen_files.add(hit.rel_path)
                snippets.append(hit)
                if len(snippets) >= max_snippets:
                    return snippets
        if len(checked_syms) >= 5:
            break

    return snippets
