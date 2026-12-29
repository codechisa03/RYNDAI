"""Microphone and streaming voice session state."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class VoiceSessionState:
    listening: bool = False
    muted: bool = False
    push_to_talk: bool = True
    device_id: str | None = None
    wake_word_enabled: bool = False
    speech_rate: float = 1.0
