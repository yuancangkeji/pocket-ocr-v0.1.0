"""A tiny template-matching OCR engine for printed Latin letters and digits.

This is deliberately not a general-purpose OCR model. It segments clean printed
text into glyphs and compares each normalized glyph with font-rendered
templates. No network, no model download, no OCR service.
"""

from __future__ import annotations

import logging
import statistics
import string
from dataclasses import dataclass
from pathlib import Path
from threading import Lock
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

from .config import Settings
from .errors import EngineUnavailableError
from .models import Alternative, Box, EngineOutput, OcrChar, OcrLine

logger = logging.getLogger(__name__)

TEMPLATE_SIZE = 32
RENDER_SIZE = 72
MAX_FONTS = 14
CHARSET = (
    string.ascii_uppercase
    + string.ascii_lowercase
    + string.digits
    + ".,:;!?-_/@#%&()[]+*=<>'\"$"
)

# A small glyph that is much shorter than the line height is probably a
# lowercase letter, even if its shape resembles a digit or uppercase letter.
_LOWER_MAP = {
    "0": "o",
    "O": "o",
    "C": "c",
    "S": "s",
    "X": "x",
    "Z": "z",
    "V": "v",
    "W": "w",
    "U": "u",
    "P": "p",
    "K": "k",
    "J": "j",
    "L": "l",
    "I": "l",
    "1": "l",
}

_COMMON_FONTS = (
    # Windows
    r"C:\Windows\Fonts\arial.ttf",
    r"C:\Windows\Fonts\arialbd.ttf",
    r"C:\Windows\Fonts\calibri.ttf",
    r"C:\Windows\Fonts\calibrib.ttf",
    r"C:\Windows\Fonts\consola.ttf",
    r"C:\Windows\Fonts\consolab.ttf",
    r"C:\Windows\Fonts\georgia.ttf",
    r"C:\Windows\Fonts\georgiab.ttf",
    r"C:\Windows\Fonts\segoeui.ttf",
    r"C:\Windows\Fonts\segoeuib.ttf",
    r"C:\Windows\Fonts\times.ttf",
    r"C:\Windows\Fonts\timesbd.ttf",
    r"C:\Windows\Fonts\verdana.ttf",
    r"C:\Windows\Fonts\verdanab.ttf",
    # Debian / Ubuntu (also used by the Docker image)
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
    "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
    "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
    # macOS
    "/System/Library/Fonts/Supplemental/Arial.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/System/Library/Fonts/Supplemental/Georgia.ttf",
    "/System/Library/Fonts/Supplemental/Times New Roman.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
)


@dataclass(frozen=True)
class GlyphStatus:
    available: bool
    fonts: int
    charset_size: int
    reason: str = ""


@dataclass(frozen=True)
class _RawGlyph:
    x1: int
    y1: int
    x2: int
    y2: int
    image: Image.Image


@dataclass
class _GlyphLibrary:
    matrix: np.ndarray
    labels: List[str]
    font_count: int

    @classmethod
    def build(cls, font_paths: Sequence[str]) -> "_GlyphLibrary":
        vectors: List[np.ndarray] = []
        labels: List[str] = []
        used_fonts = set()

        for font_path in font_paths:
            try:
                font = ImageFont.truetype(font_path, RENDER_SIZE)
            except (OSError, ValueError):
                continue

            before = len(vectors)
            for char in CHARSET:
                canvas = Image.new("L", (RENDER_SIZE * 2, RENDER_SIZE * 2), 0)
                draw = ImageDraw.Draw(canvas)
                draw.text((RENDER_SIZE // 3, RENDER_SIZE // 3), char, font=font, fill=255)
                bbox = canvas.getbbox()
                if not bbox:
                    continue
                glyph = canvas.crop(bbox)
                vectors.append(_normalize_glyph(glyph))
                labels.append(char)
            if len(vectors) > before:
                used_fonts.add(font_path)

        if not vectors:
            raise EngineUnavailableError(
                "GLYPH_FONTS_MISSING",
                "没有找到可用的字体文件，无法建立字母模板",
            )

        matrix = np.stack(vectors)
        # Rows are already L2-normalized; normalize once more defensively.
        norms = np.linalg.norm(matrix, axis=1, keepdims=True)
        matrix = matrix / np.maximum(norms, 1e-6)
        logger.info(
            "Built glyph template library: %s templates from %s fonts",
            len(labels),
            len(used_fonts),
        )
        return cls(matrix=matrix, labels=labels, font_count=len(used_fonts))

    def scores(self, vector: np.ndarray) -> Dict[str, float]:
        raw = self.matrix @ vector
        best: Dict[str, float] = {}
        for index, label in enumerate(self.labels):
            value = float(raw[index])
            if value > best.get(label, -2.0):
                best[label] = value
        return best


def _normalize_glyph(glyph: Image.Image) -> np.ndarray:
    glyph = ImageOps.pad(
        glyph.convert("L"),
        (TEMPLATE_SIZE, TEMPLATE_SIZE),
        color=0,
        centering=(0.5, 0.5),
    )
    array = np.asarray(glyph, dtype=np.float32) / 255.0
    array -= float(array.mean())
    norm = float(np.linalg.norm(array))
    if norm < 1e-6:
        return array.ravel()
    return (array / norm).ravel()


def _otsu_threshold(gray: np.ndarray) -> int:
    histogram = np.bincount(gray.ravel(), minlength=256).astype(np.float64)
    total = gray.size
    total_sum = float(np.dot(np.arange(256), histogram))
    weight_background = 0.0
    sum_background = 0.0
    best_threshold = 127
    best_variance = -1.0

    for threshold in range(256):
        weight_background += histogram[threshold]
        if weight_background == 0:
            continue
        weight_foreground = total - weight_background
        if weight_foreground == 0:
            break
        sum_background += threshold * histogram[threshold]
        mean_background = sum_background / weight_background
        mean_foreground = (total_sum - sum_background) / weight_foreground
        variance = (
            weight_background
            * weight_foreground
            * (mean_background - mean_foreground) ** 2
        )
        if variance > best_variance:
            best_variance = variance
            best_threshold = threshold
    return best_threshold


def _to_binary(image: Image.Image, max_side: int) -> Tuple[np.ndarray, float]:
    gray = ImageOps.autocontrast(image.convert("L"))
    factor = 1.0
    if max(gray.size) < 1400:
        factor = 2.0
    elif max(gray.size) > max_side:
        factor = max_side / max(gray.size)

    if factor != 1.0:
        gray = gray.resize(
            (max(1, int(gray.width * factor)), max(1, int(gray.height * factor))),
            Image.LANCZOS,
        )

    array = np.asarray(gray, dtype=np.uint8)
    threshold = _otsu_threshold(array)
    mask = array < threshold
    if mask.mean() > 0.55:
        mask = ~mask

    # Remove long vertical/horizontal rules (paper borders, colored strips),
    # but only on page-sized inputs so a tightly cropped single line survives.
    if mask.shape[0] > 300:
        column_density = mask.mean(axis=0)
        mask[:, column_density > 0.8] = False
    if mask.shape[1] > 300:
        row_density = mask.mean(axis=1)
        mask[row_density > 0.8, :] = False

    # A light opening removes salt noise while keeping normal strokes.
    mask_image = Image.fromarray((mask * 255).astype(np.uint8), mode="L")
    mask_image = mask_image.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(3))
    return np.asarray(mask_image) > 127, gray.width / image.width


def _segment(mask: np.ndarray) -> List[List[_RawGlyph]]:
    height, width = mask.shape
    if width == 0 or height == 0 or not mask.any():
        return []

    row_threshold = max(1, int(width * 0.002))
    row_on = mask.sum(axis=1) > row_threshold
    row_runs: List[Tuple[int, int]] = []
    start: Optional[int] = None
    for y, enabled in enumerate(row_on):
        if enabled and start is None:
            start = y
        elif not enabled and start is not None:
            if y - start >= 5:
                row_runs.append((start, y))
            start = None
    if start is not None and height - start >= 5:
        row_runs.append((start, height))

    lines: List[List[_RawGlyph]] = []
    for top, bottom in row_runs:
        band = mask[top:bottom]
        column_on = band.sum(axis=0) > 0
        column_runs: List[Tuple[int, int]] = []
        start = None
        for x, enabled in enumerate(column_on):
            if enabled and start is None:
                start = x
            elif not enabled and start is not None:
                if x - start >= 2:
                    column_runs.append((start, x))
                start = None
        if start is not None and width - start >= 2:
            column_runs.append((start, width))

        glyphs: List[_RawGlyph] = []
        for x1, x2 in column_runs:
            sub = band[:, x1:x2]
            rows = np.flatnonzero(sub.any(axis=1))
            if rows.size == 0:
                continue
            y1, y2 = top + int(rows[0]), top + int(rows[-1]) + 1
            if (x2 - x1) < 2 or (y2 - y1) < 4:
                continue
            glyph_image = Image.fromarray(
                (sub[rows[0] : rows[-1] + 1] * 255).astype(np.uint8),
                mode="L",
            )
            glyphs.append(_RawGlyph(x1=x1, y1=y1, x2=x2, y2=y2, image=glyph_image))

        # Drop tiny punctuation-like noise.
        if glyphs:
            heights = [glyph.y2 - glyph.y1 for glyph in glyphs]
            min_height = max(3, int(statistics.median(heights) * 0.18))
            glyphs = [glyph for glyph in glyphs if glyph.y2 - glyph.y1 >= min_height]
        if glyphs:
            lines.append(glyphs)
    return lines


def discover_font_paths(extra: Sequence[str] = ()) -> List[str]:
    candidates = list(extra) + list(_COMMON_FONTS)
    discovered: List[str] = []
    seen = set()

    for raw_path in candidates:
        path = Path(raw_path).expanduser()
        if not path.is_file():
            continue
        resolved = str(path.resolve())
        if resolved in seen:
            continue
        try:
            ImageFont.truetype(resolved, 24)
        except (OSError, ValueError):
            continue
        seen.add(resolved)
        discovered.append(resolved)
        if len(discovered) >= MAX_FONTS:
            break
    return discovered


class TemplateOcrEngine:
    name = "template"
    label = "内置模板"

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._font_paths = discover_font_paths(settings.font_paths)
        self._library: Optional[_GlyphLibrary] = None
        self._lock = Lock()

    def status(self) -> GlyphStatus:
        if not self._font_paths:
            return GlyphStatus(
                available=False,
                fonts=0,
                charset_size=len(CHARSET),
                reason="没有找到可用字体；可通过 OCR_FONT_PATHS 指定 TTF/TTC 字体",
            )
        return GlyphStatus(
            available=True,
            fonts=len(self._font_paths),
            charset_size=len(CHARSET),
        )

    def _get_library(self) -> _GlyphLibrary:
        if self._library is not None:
            return self._library
        with self._lock:
            if self._library is None:
                self._library = _GlyphLibrary.build(self._font_paths)
        return self._library

    def recognize(self, image: Image.Image, lang: str = "auto") -> EngineOutput:
        status = self.status()
        if not status.available:
            raise EngineUnavailableError("GLYPH_ENGINE_UNAVAILABLE", status.reason)
        library = self._get_library()
        mask, scale = _to_binary(image, self.settings.processing_max_side)
        segmented = _segment(mask)

        lines: List[OcrLine] = []
        warnings: List[str] = []
        for raw_glyphs in segmented:
            line = self._recognize_line(raw_glyphs, library, scale, image.size)
            if line.text.strip():
                lines.append(line)
                if line.confidence < 55:
                    warnings.append("部分字符置信度较低，建议上传更清晰的印刷体图片")

        text = "\n".join(line.text for line in lines)
        if not text:
            warnings.append("没有检测到清晰的拉丁字母或数字，试试更高对比度的图片")
        return EngineOutput(text=text, lines=lines, warnings=warnings, lang="latin")

    def _recognize_line(
        self,
        glyphs: List[_RawGlyph],
        library: _GlyphLibrary,
        scale: float,
        image_size: Tuple[int, int],
    ) -> OcrLine:
        heights = [glyph.y2 - glyph.y1 for glyph in glyphs]
        line_height = max(heights)
        median_height = statistics.median(heights) if heights else 1
        widths = [glyph.x2 - glyph.x1 for glyph in glyphs]
        gaps = [
            glyphs[index].x1 - glyphs[index - 1].x2
            for index in range(1, len(glyphs))
        ]
        space_flags = _detect_spaces(gaps, widths, median_height)

        chars: List[OcrChar] = []
        space_before: List[bool] = []
        for index, glyph in enumerate(glyphs):
            add_space = space_flags[index - 1] if index > 0 else False

            vector = _normalize_glyph(glyph.image)
            scores = library.scores(vector)
            chosen, confidence, alternatives = _choose_char(
                scores,
                glyph_height=glyph.y2 - glyph.y1,
                line_height=line_height,
            )
            space_before.append(add_space)
            chars.append(
                OcrChar(
                    char=chosen,
                    confidence=confidence,
                    box=_map_box(glyph, scale, image_size),
                    alternatives=alternatives,
                )
            )

        _apply_numeric_context(chars, space_before)
        _apply_case_context(chars, space_before)
        parts: List[str] = []
        for index, char in enumerate(chars):
            if space_before[index]:
                parts.append(" ")
            parts.append(char.char)
        text = "".join(parts).strip()
        if len(text) <= 1 and text and text in ".,:;!?'\"-_":
            return OcrLine(text="", confidence=0.0, box=Box(0, 0, 0, 0), chars=[])

        confidence = (
            round(sum(char.confidence for char in chars) / len(chars), 1) if chars else 0.0
        )
        return OcrLine(
            text=text,
            confidence=confidence,
            box=_line_box(chars),
            chars=chars,
        )


_DIGIT_CONTEXT_MAP = {
    "O": "0",
    "o": "0",
    "D": "0",
    "l": "1",
    "I": "1",
    "|": "1",
    "Z": "2",
    "z": "2",
    "A": "4",
    "S": "5",
    "s": "5",
    "G": "6",
    "g": "6",
    "T": "7",
    "B": "8",
    "q": "9",
}


def _detect_spaces(
    gaps: List[int], widths: List[int], median_height: float
) -> List[bool]:
    """Find word gaps by looking for the biggest jump in the gap distribution."""

    flags = [False] * len(gaps)
    if len(gaps) < 2:
        return flags
    values = sorted({gap for gap in gaps if gap > 0})
    if len(values) < 2:
        return flags

    best_low = 0
    best_high = 0
    best_difference = 0
    for index in range(1, len(values)):
        low = values[index - 1]
        high = values[index]
        difference = high - low
        if high > low * 1.25 and difference > best_difference:
            best_low, best_high, best_difference = low, high, difference
    if best_difference < 6:
        return flags

    threshold = (best_low + best_high) / 2.0
    minimum = max(6.0, median_height * 0.12)
    narrow_width = median_height * 0.25
    for index, gap in enumerate(gaps):
        if gap > threshold and gap >= minimum and widths[index] >= narrow_width:
            flags[index] = True
    return flags


def _apply_numeric_context(chars: List[OcrChar], space_before: List[bool]) -> None:
    """Fix obvious digit/letter confusions inside a numeric run."""

    for index, char in enumerate(chars):
        previous = (
            chars[index - 1].char
            if index > 0 and not space_before[index]
            else ""
        )
        following = (
            chars[index + 1].char
            if index + 1 < len(chars) and not space_before[index + 1]
            else ""
        )
        if not (previous.isdigit() or following.isdigit()):
            continue
        replacement = _DIGIT_CONTEXT_MAP.get(char.char)
        if not replacement or replacement == char.char:
            continue
        original = char.char
        char.char = replacement
        char.confidence = min(char.confidence, 60.0)
        char.alternatives.insert(0, Alternative(char=original, confidence=char.confidence))


def _apply_case_context(chars: List[OcrChar], space_before: List[bool]) -> None:
    """Use neighboring letters to resolve the common I/l ambiguity."""

    for index, char in enumerate(chars):
        if char.char not in {"I", "l"}:
            continue
        previous = (
            chars[index - 1].char
            if index > 0 and not space_before[index]
            else ""
        )
        following = (
            chars[index + 1].char
            if index + 1 < len(chars) and not space_before[index + 1]
            else ""
        )
        neighbor_upper = (previous.isupper() or following.isupper())
        neighbor_lower = (previous.islower() or following.islower())
        if neighbor_upper and not neighbor_lower and char.char == "l":
            char.char = "I"
        elif neighbor_lower and not neighbor_upper and char.char == "I":
            char.char = "l"
        else:
            continue
        char.confidence = min(char.confidence, 65.0)
        char.alternatives.append(
            Alternative(char="l" if char.char == "I" else "I", confidence=5.0)
        )


def _choose_char(
    scores: Dict[str, float],
    glyph_height: int,
    line_height: int,
) -> Tuple[str, float, List[Alternative]]:
    if not scores:
        return "", 0.0, []

    ranked = sorted(scores.items(), key=lambda item: item[1], reverse=True)
    chosen = ranked[0][0]

    if line_height and glyph_height < line_height * 0.78:
        lower = _LOWER_MAP.get(chosen)
        if lower and scores.get(lower, -2.0) >= scores[chosen] - 0.12:
            chosen = lower

    top = ranked[:8]
    raw = np.array([score for _, score in top], dtype=np.float64) * 10.0
    raw -= raw.max()
    probabilities = np.exp(raw)
    probabilities /= probabilities.sum()
    char_to_probability = {
        char: float(probabilities[index])
        for index, (char, _) in enumerate(top)
    }
    confidence = round(char_to_probability.get(chosen, 0.0) * 100, 1)

    alternatives: List[Alternative] = []
    for char, score in ranked[:3]:
        if char == chosen:
            continue
        alternatives.append(
            Alternative(
                char=char,
                confidence=round(char_to_probability.get(char, 0.0) * 100, 1),
            )
        )
    return chosen, confidence, alternatives


def _map_box(glyph: _RawGlyph, scale: float, image_size: Tuple[int, int]) -> Box:
    width, height = image_size
    x = int(round(glyph.x1 / scale))
    y = int(round(glyph.y1 / scale))
    x2 = int(round(glyph.x2 / scale))
    y2 = int(round(glyph.y2 / scale))
    x = max(0, min(width - 1, x))
    y = max(0, min(height - 1, y))
    x2 = max(x + 1, min(width, x2))
    y2 = max(y + 1, min(height, y2))
    return Box(x=x, y=y, width=x2 - x, height=y2 - y)


def _line_box(chars: List[OcrChar]) -> Box:
    if not chars:
        return Box(0, 0, 0, 0)
    left = min(char.box.x for char in chars)
    top = min(char.box.y for char in chars)
    right = max(char.box.x + char.box.width for char in chars)
    bottom = max(char.box.y + char.box.height for char in chars)
    return Box(left, top, right - left, bottom - top)
