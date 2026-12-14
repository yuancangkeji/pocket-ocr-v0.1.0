"""OCR orchestration."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from time import perf_counter
from typing import List

from .errors import EngineUnavailableError
from .imaging import LoadedImage
from .models import OcrResponse
from .tesseract_engine import TesseractOcrEngine
from .template_engine import TemplateOcrEngine

VALID_MODES = {"auto", "text", "glyphs"}


def _dedupe(values: List[str]) -> List[str]:
    seen = set()
    result = []
    for value in values:
        if value and value not in seen:
            seen.add(value)
            result.append(value)
    return result


class OcrService:
    def __init__(
        self,
        text_engine: TesseractOcrEngine,
        glyph_engine: TemplateOcrEngine,
    ) -> None:
        self.text_engine = text_engine
        self.glyph_engine = glyph_engine

    def recognize(
        self,
        loaded: LoadedImage,
        mode: str = "auto",
        lang: str = "auto",
    ) -> OcrResponse:
        if mode not in VALID_MODES:
            raise EngineUnavailableError(
                "INVALID_MODE", "mode 必须是 auto、text 或 glyphs"
            )

        warnings: List[str] = []
        actual_mode = mode
        if mode == "auto":
            if self.text_engine.status().available:
                actual_mode = "text"
            else:
                actual_mode = "glyphs"
                warnings.append(
                    "未检测到可用的 Tesseract，已使用内置字母/数字模板"
                )

        started = perf_counter()
        if actual_mode == "text":
            text_status = self.text_engine.status()
            if not text_status.available:
                raise EngineUnavailableError(
                    "TESSERACT_UNAVAILABLE",
                    text_status.reason or "Tesseract 当前不可用",
                )
            output = self.text_engine.recognize(loaded.image, lang)
            engine = self.text_engine.name
        else:
            glyph_status = self.glyph_engine.status()
            if not glyph_status.available:
                raise EngineUnavailableError(
                    "GLYPH_ENGINE_UNAVAILABLE",
                    glyph_status.reason or "模板引擎当前不可用",
                )
            output = self.glyph_engine.recognize(loaded.image, lang)
            engine = self.glyph_engine.name
            warnings.append("模板模式仅识别清晰的印刷拉丁字母、数字和常用符号")

        warnings.extend(output.warnings)
        elapsed_ms = max(0, int((perf_counter() - started) * 1000))
        return OcrResponse(
            engine=engine,
            mode=actual_mode,
            lang=output.lang or lang,
            text=output.text,
            lines=output.lines,
            width=loaded.width,
            height=loaded.height,
            warnings=_dedupe(warnings),
            elapsed_ms=elapsed_ms,
            request_id=uuid.uuid4().hex[:16],
            created_at=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        )
