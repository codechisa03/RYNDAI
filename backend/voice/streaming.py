"""Voice streaming session coordinator."""

from __future__ import annotations

from .microphone import VoiceSessionState
from .transcription import TranscriptResult, contains_wake_word, detect_script_language
from .vad import VoiceActivityDetector


class VoiceStreamManager:
    def __init__(self) -> None:
        self.state = VoiceSessionState()
        self.vad = VoiceActivityDetector()

    def process_transcript(self, text: str, *, is_final: bool = True) -> TranscriptResult:
        lang = detect_script_language(text)
        return TranscriptResult(text=text, language=lang, is_final=is_final)

    def should_wake(self, text: str) -> bool:
        return self.state.wake_word_enabled and contains_wake_word(text)
