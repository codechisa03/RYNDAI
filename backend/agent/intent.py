"""Multilingual (English, Tamil, Tanglish) intent normalization and context enrichment."""

from __future__ import annotations

from typing import Any

from backend.voice.transcription import detect_script_language

RYNDAI_SYSTEM_PROMPT = (
    "You are RYNDAI, a real-time intelligent desktop AI assistant. "
    "Understand the user's actual objective in English, Tamil, or mixed Tamil-English (Tanglish). "
    "Always ground decisions in the active application, window title, and visible screen elements. "
    "Never invent results or execute raw shell commands; return only validated structured desktop actions."
)

_TAMIL_ACTION_HINTS: dict[str, str] = {
    "திற": "open",
    "திறக்கவும்": "open",
    "கிளிக்": "click",
    "அழுத்து": "click",
    "டைப்": "type",
    "எழுது": "type",
    "தேடு": "search",
    "நிறுத்து": "stop",
    "மூடு": "close",
    "பார்": "observe",
    "ஸ்க்ரோல்": "scroll",
}


def build_contextual_prompt(objective: str, observation: dict[str, Any]) -> dict[str, Any]:
    """Enrich user objective with detected language, Tamil hints, and live screen context."""
    lang = detect_script_language(objective)
    hints = [eng for ta, eng in _TAMIL_ACTION_HINTS.items() if ta in objective]
    return {
        "system_prompt": RYNDAI_SYSTEM_PROMPT,
        "language": lang,
        "objective": objective.strip(),
        "action_hints": sorted(set(hints)),
        "screen_context": {
            "observation_id": observation.get("observation_id", "obs_0"),
            "active_application": observation.get("active_application", "Desktop"),
            "window_title": observation.get("window_title") or observation.get("active_window", ""),
            "screen_width": observation.get("screen_width", 0),
            "screen_height": observation.get("screen_height", 0),
            "cursor": [observation.get("cursor_x", 0), observation.get("cursor_y", 0)],
            "visible_elements_count": len(observation.get("visible_elements", observation.get("controls", []))),
        },
    }
