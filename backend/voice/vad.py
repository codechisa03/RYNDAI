"""Voice Activity Detection (VAD) for real-time audio frames."""

from __future__ import annotations

import numpy as np


class VoiceActivityDetector:
    """RMS energy-based VAD for PCM16 audio frames."""

    def __init__(self, energy_threshold: float = 0.015) -> None:
        self.energy_threshold = energy_threshold

    def is_speech(self, pcm16_bytes: bytes) -> bool:
        if not pcm16_bytes or len(pcm16_bytes) < 2:
            return False
        samples = np.frombuffer(pcm16_bytes, dtype=np.int16).astype(np.float32) / 32768.0
        rms = float(np.sqrt(np.mean(samples * samples)))
        return rms >= self.energy_threshold
