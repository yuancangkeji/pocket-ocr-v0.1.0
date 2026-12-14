"""Shared OCR data structures."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List


@dataclass(frozen=True)
class Box:
    x: int
    y: int
    width: int
    height: int


@dataclass(frozen=True)
class Alternative:
    char: str
    confidence: float


@dataclass
class OcrChar:
    char: str
    confidence: float
    box: Box
    alternatives: List[Alternative] = field(default_factory=list)


@dataclass
class OcrLine:
    text: str
    confidence: float
    box: Box
    chars: List[OcrChar] = field(default_factory=list)


@dataclass
class EngineOutput:
    text: str
    lines: List[OcrLine]
    warnings: List[str] = field(default_factory=list)
    lang: str = ""


@dataclass
class OcrResponse:
    engine: str
    mode: str
    lang: str
    text: str
    lines: List[OcrLine]
    width: int
    height: int
    warnings: List[str]
    elapsed_ms: int
    request_id: str
    created_at: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
