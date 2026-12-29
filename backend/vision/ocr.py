"""OCR abstraction (Priority 3) for extracting visible text."""

from __future__ import annotations

from PIL import Image


class OCREngine:
    """Extracts visible text from screen regions when OCR backend is available."""

    def extract_text(self, image: Image.Image) -> str:
        # Optional PaddleOCR / Tesseract integration hook.
        return ""
