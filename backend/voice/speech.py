"""Text-to-speech output with speed control."""

from __future__ import annotations

import subprocess
import sys


class SpeechSynthesizer:
    """Speaks responses using Windows SAPI (or Piper when configured)."""

    def __init__(self, rate: int = 0) -> None:
        self.rate = max(-10, min(10, rate))

    def speak(self, text: str) -> bool:
        if not text.strip():
            return False
        if sys.platform != "win32":
            return False
        safe_text = text.replace("'", "''")
        ps_cmd = (
            "Add-Type -AssemblyName System.Speech; "
            "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
            f"$s.Rate = {self.rate}; "
            f"$s.Speak('{safe_text}')"
        )
        subprocess.Popen(["powershell", "-NoProfile", "-Command", ps_cmd], shell=False)
        return True
