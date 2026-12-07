#!/usr/bin/env python3
"""Compatibility facade re-exporting the v2 Agentic Live Interpreter engine."""

from .agentic_engine import (
    InterpretationCard,
    ask_sidekick,
    interpret_reply,
    load_cards,
    load_config,
    resolve_gemini_api_key,
    save_config,
    sync_live_english_replies,
)
from .session_context import get_latest_agent_reply

__all__ = [
    "InterpretationCard",
    "ask_sidekick",
    "interpret_reply",
    "load_cards",
    "load_config",
    "resolve_gemini_api_key",
    "save_config",
    "sync_live_english_replies",
    "get_latest_agent_reply",
]
