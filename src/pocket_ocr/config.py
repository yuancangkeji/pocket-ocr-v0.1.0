"""Environment-based configuration."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Mapping, Optional, Tuple

DEFAULT_MAX_IMAGE_MB = 10.0
DEFAULT_MAX_PIXELS = 24_000_000
DEFAULT_MAX_SIDE = 3200
DEFAULT_TIMEOUT = 25.0
DEFAULT_RATE_LIMIT = 20


def _text(env: Mapping[str, str], name: str, default: str = "") -> str:
    return str(env.get(name, default) or "").strip()


def _float(env: Mapping[str, str], name: str, default: float) -> float:
    raw = _text(env, name)
    if not raw:
        return default
    try:
        value = float(raw)
    except ValueError as exc:
        raise ValueError(f"{name} 必须是数字") from exc
    return value


def _int(env: Mapping[str, str], name: str, default: int) -> int:
    raw = _text(env, name)
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise ValueError(f"{name} 必须是整数") from exc


def _bool(env: Mapping[str, str], name: str, default: bool = False) -> bool:
    raw = _text(env, name).lower()
    if not raw:
        return default
    if raw in {"1", "true", "yes", "on"}:
        return True
    if raw in {"0", "false", "no", "off"}:
        return False
    raise ValueError(f"{name} 必须是 true 或 false")


def _split_paths(raw: str) -> Tuple[str, ...]:
    if not raw:
        return ()
    return tuple(item.strip() for item in raw.split(os.pathsep) if item.strip())


@dataclass(frozen=True)
class Settings:
    """Runtime settings. There is no cloud credential to configure."""

    tesseract_cmd: Optional[str] = None
    tessdata_dir: Optional[str] = None
    font_paths: Tuple[str, ...] = ()
    tesseract_psm: int = 6
    max_image_mb: float = DEFAULT_MAX_IMAGE_MB
    max_image_pixels: int = DEFAULT_MAX_PIXELS
    processing_max_side: int = DEFAULT_MAX_SIDE
    ocr_timeout_seconds: float = DEFAULT_TIMEOUT
    rate_limit_per_minute: int = DEFAULT_RATE_LIMIT
    trust_proxy_headers: bool = False
    cors_origins: Tuple[str, ...] = ()
    log_level: str = "INFO"

    def __post_init__(self) -> None:
        if self.max_image_mb <= 0 or self.max_image_mb > 50:
            raise ValueError("MAX_IMAGE_MB 必须在 0–50 之间")
        if self.max_image_pixels < 10_000:
            raise ValueError("MAX_IMAGE_PIXELS 不能小于 10000")
        if self.processing_max_side < 100:
            raise ValueError("PROCESSING_MAX_SIDE 不能小于 100")
        if self.ocr_timeout_seconds <= 0:
            raise ValueError("OCR_TIMEOUT_SECONDS 必须大于 0")
        if not 1 <= self.tesseract_psm <= 13:
            raise ValueError("TESSERACT_PSM 必须在 1–13 之间")
        if self.rate_limit_per_minute < 0:
            raise ValueError("RATE_LIMIT_PER_MINUTE 不能小于 0")

    @property
    def max_image_bytes(self) -> int:
        return int(self.max_image_mb * 1024 * 1024)

    @classmethod
    def from_env(cls, env: Optional[Mapping[str, str]] = None) -> "Settings":
        if env is None:
            try:
                from dotenv import load_dotenv

                load_dotenv()
            except ImportError:
                pass
            env = os.environ

        cors_raw = _text(env, "CORS_ORIGINS")
        return cls(
            tesseract_cmd=_text(env, "TESSERACT_CMD") or None,
            tessdata_dir=_text(env, "TESSDATA_DIR") or None,
            font_paths=_split_paths(_text(env, "OCR_FONT_PATHS")),
            tesseract_psm=_int(env, "TESSERACT_PSM", 6),
            max_image_mb=_float(env, "MAX_IMAGE_MB", DEFAULT_MAX_IMAGE_MB),
            max_image_pixels=_int(env, "MAX_IMAGE_PIXELS", DEFAULT_MAX_PIXELS),
            processing_max_side=_int(env, "PROCESSING_MAX_SIDE", DEFAULT_MAX_SIDE),
            ocr_timeout_seconds=_float(env, "OCR_TIMEOUT_SECONDS", DEFAULT_TIMEOUT),
            rate_limit_per_minute=_int(env, "RATE_LIMIT_PER_MINUTE", DEFAULT_RATE_LIMIT),
            trust_proxy_headers=_bool(env, "TRUST_PROXY_HEADERS", False),
            cors_origins=tuple(
                item.strip() for item in cors_raw.split(",") if item.strip()
            ),
            log_level=_text(env, "LOG_LEVEL", "INFO").upper() or "INFO",
        )
