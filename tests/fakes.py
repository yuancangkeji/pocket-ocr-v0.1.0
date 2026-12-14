"""Deterministic engines for API tests."""

from __future__ import annotations

from PIL import Image

from pocket_ocr.models import (
    Alternative,
    Box,
    EngineOutput,
    OcrChar,
    OcrLine,
)
from pocket_ocr.tesseract_engine import TesseractStatus
from pocket_ocr.template_engine import GlyphStatus


class FakeTextEngine:
    name = "tesseract"

    def __init__(self, available: bool = True, text: str = "Hello OCR") -> None:
        self._status = TesseractStatus(
            available=available,
            version="test",
            languages=["eng", "chi_sim"] if available else [],
            reason="" if available else "test: unavailable",
        )
        self.text = text

    def status(self, refresh: bool = False) -> TesseractStatus:
        return self._status

    def recognize(self, image: Image.Image, lang: str = "auto") -> EngineOutput:
        line = OcrLine(
            text=self.text,
            confidence=91.5,
            box=Box(10, 10, 200, 30),
        )
        return EngineOutput(text=self.text, lines=[line], lang=lang or "eng")


class FakeGlyphEngine:
    name = "template"

    def __init__(self, available: bool = True, text: str = "ABC 123") -> None:
        self._status = GlyphStatus(
            available=available,
            fonts=4 if available else 0,
            charset_size=87,
            reason="" if available else "test: unavailable",
        )
        self.text = text

    def status(self) -> GlyphStatus:
        return self._status

    def recognize(self, image: Image.Image, lang: str = "auto") -> EngineOutput:
        chars = [
            OcrChar(
                char=char,
                confidence=88.0,
                box=Box(10 + index * 20, 10, 16, 24),
                alternatives=[Alternative(char="?", confidence=3.0)],
            )
            for index, char in enumerate(self.text)
            if char != " "
        ]
        line = OcrLine(
            text=self.text,
            confidence=88.0,
            box=Box(10, 10, len(self.text) * 20, 24),
            chars=chars,
        )
        return EngineOutput(text=self.text, lines=[line], lang="latin")
