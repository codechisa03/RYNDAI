"""Multilingual speech transcription supporting English, Tamil, and mixed Tamil-English."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class TranscriptResult:
    text: str
    language: str
    is_final: bool = True
    confidence: float = 1.0


def detect_script_language(text: str) -> str:
    """Detect English ('en'), Tamil ('ta'), or mixed Tamil-English ('ta-en')."""
    has_tamil = any("\u0B80" <= ch <= "\u0BFF" for ch in text)
    has_latin = any(("a" <= ch <= "z") or ("A" <= ch <= "Z") for ch in text)
    if has_tamil and has_latin:
        return "ta-en"
    if has_tamil:
        return "ta"
    return "en"


def contains_wake_word(text: str, wake_word: str = "hey ryndai") -> bool:
    return wake_word.lower() in text.lower()
