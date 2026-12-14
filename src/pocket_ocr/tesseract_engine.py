"""Local Tesseract CLI adapter.

The app talks to the installed ``tesseract`` binary over stdin/stdout. There is
no cloud call and no Python OCR wrapper dependency.
"""

from __future__ import annotations

import io
import logging
import os
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from threading import Lock, Timer
from time import monotonic
from typing import Dict, Iterable, List, Optional, Tuple

from PIL import Image

from .config import Settings
from .errors import EngineUnavailableError, OcrEngineError, OcrTimeoutError
from .imaging import prepare_for_tesseract
from .models import Box, EngineOutput, OcrLine

logger = logging.getLogger(__name__)

_CJK = r"\u4e00-\u9fff"
_CJK_SPACE_RE = re.compile(rf"(?<=[{_CJK}])\s+(?=[{_CJK}])")
_CJK_PUNCT_RE = re.compile(r"\s+(?=[，。！？；：、）》】])")
_LANG_RE = re.compile(r"^[a-z][a-z0-9_]*$")


@dataclass(frozen=True)
class TesseractStatus:
    available: bool
    version: str = ""
    languages: List[str] = field(default_factory=list)
    tessdata_dir: str = ""
    reason: str = ""


@dataclass
class _Word:
    text: str
    confidence: float
    left: int
    top: int
    width: int
    height: int
    block: int
    paragraph: int
    line: int
    word: int


class TesseractOcrEngine:
    name = "tesseract"
    label = "本地 Tesseract"

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._command = self._find_command(settings.tesseract_cmd)
        self._tessdata = self._find_tessdata(settings.tessdata_dir, self._command)
        self._status: Optional[TesseractStatus] = None
        self._status_at = 0.0
        self._lock = Lock()

    @staticmethod
    def _find_command(configured: Optional[str]) -> Optional[str]:
        candidate = configured or os.environ.get("TESSERACT_CMD") or ""
        if candidate:
            path = shutil.which(candidate) or candidate
            if Path(path).is_file():
                return str(Path(path).resolve())
            return None
        return shutil.which("tesseract")

    @staticmethod
    def _find_tessdata(configured: Optional[str], command: Optional[str]) -> str:
        candidates: List[Path] = []
        if configured:
            candidates.append(Path(configured).expanduser())
        env_prefix = os.environ.get("TESSDATA_PREFIX")
        if env_prefix:
            prefix = Path(env_prefix).expanduser()
            if any(prefix.glob("*.traineddata")):
                candidates.append(prefix)
            else:
                candidates.append(prefix / "tessdata")
        if command:
            binary_dir = Path(command).resolve().parent
            candidates.extend(
                [
                    binary_dir / "tessdata",
                    binary_dir.parent / "share" / "tessdata",
                    binary_dir.parent / "share" / "tesseract-ocr" / "tessdata",
                ]
            )
        candidates.extend(
            [
                Path("/usr/share/tesseract-ocr/5/tessdata"),
                Path("/usr/share/tesseract-ocr/4.00/tessdata"),
                Path("/usr/share/tessdata"),
                Path("/usr/local/share/tessdata"),
                Path(r"C:\Program Files\Tesseract-OCR\tessdata"),
            ]
        )
        # Debian installs language data under a versioned directory.
        candidates.extend(sorted(Path("/usr/share/tesseract-ocr").glob("*/tessdata")))

        for candidate in candidates:
            if candidate.is_dir() and any(candidate.glob("*.traineddata")):
                return str(candidate)
        return ""

    def _list_langs_command(self) -> List[str]:
        command = [self._command or "tesseract", "--list-langs"]
        if self._tessdata:
            command.extend(["--tessdata-dir", self._tessdata])
        return command

    def status(self, refresh: bool = False) -> TesseractStatus:
        now = monotonic()
        if not refresh and self._status is not None and now - self._status_at < 30:
            return self._status
        with self._lock:
            if not refresh and self._status is not None and now - self._status_at < 30:
                return self._status
            self._status = self._probe()
            self._status_at = now
            return self._status

    def _probe(self) -> TesseractStatus:
        if not self._command:
            return TesseractStatus(
                available=False,
                reason="未找到 tesseract 命令；可设置 TESSERACT_CMD",
            )
        try:
            version_result = subprocess.run(
                [self._command, "--version"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=10,
            )
            version = (version_result.stdout or version_result.stderr).splitlines()
            version_text = version[0].strip() if version else ""
            lang_result = subprocess.run(
                self._list_langs_command(),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=10,
            )
            languages = self._parse_languages(lang_result.stdout or lang_result.stderr)
            usable = [language for language in languages if language != "osd"]
            if not usable:
                return TesseractStatus(
                    available=False,
                    version=version_text,
                    languages=languages,
                    tessdata_dir=self._tessdata,
                    reason="Tesseract 可用，但没有找到语言包（至少需要 eng）",
                )
            return TesseractStatus(
                available=True,
                version=version_text,
                languages=usable,
                tessdata_dir=self._tessdata,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            logger.warning("Tesseract probe failed: %s", exc)
            return TesseractStatus(
                available=False,
                reason=f"无法运行 tesseract: {exc}",
            )

    @staticmethod
    def _parse_languages(output: str) -> List[str]:
        languages: List[str] = []
        for line in output.splitlines():
            value = line.strip()
            if not value or value.lower().startswith(("list of", "error", "warning")):
                continue
            if _LANG_RE.match(value):
                languages.append(value)
        return sorted(set(languages))

    def resolve_language(self, requested: str) -> Tuple[str, List[str]]:
        status = self.status()
        if not status.available:
            raise EngineUnavailableError(
                "TESSERACT_UNAVAILABLE",
                status.reason or "Tesseract 当前不可用",
            )

        available = [language for language in status.languages if language != "osd"]
        requested = (requested or "auto").strip().lower()
        warnings: List[str] = []

        if requested == "auto":
            if "chi_sim" in available and "eng" in available:
                return "chi_sim+eng", warnings
            if "eng" in available:
                return "eng", warnings
            if "chi_sim" in available:
                return "chi_sim", warnings
            return available[0], warnings

        requested_parts = [part for part in requested.split("+") if _LANG_RE.match(part)]
        usable_parts = [part for part in requested_parts if part in available]
        if usable_parts:
            if len(usable_parts) != len(requested_parts):
                missing = ",".join(part for part in requested_parts if part not in available)
                warnings.append(f"语言包 {missing} 未安装，已使用 {'+'.join(usable_parts)}")
            return "+".join(usable_parts), warnings

        if "eng" in available:
            warnings.append(f"语言 {requested} 未安装，已回退到 eng")
            return "eng", warnings
        fallback = available[0]
        warnings.append(f"语言 {requested} 未安装，已回退到 {fallback}")
        return fallback, warnings

    def recognize(self, image: Image.Image, lang: str = "auto") -> EngineOutput:
        status = self.status()
        if not status.available:
            raise EngineUnavailableError(
                "TESSERACT_UNAVAILABLE",
                status.reason or "Tesseract 当前不可用",
            )
        language, warnings = self.resolve_language(lang)

        work, scale = prepare_for_tesseract(image, self.settings.processing_max_side)
        buffer = io.BytesIO()
        work.save(buffer, format="PNG", dpi=(300, 300))
        png_bytes = buffer.getvalue()
        tsv = self._run_ocr(png_bytes, language, output_format="tsv")

        words = self._parse_tsv(tsv)
        if words:
            lines = self._group_lines(words, scale, image.size, language)
        elif "chi_sim" in language:
            # Tesseract 3's TSV/hOCR output can be empty for Chinese even
            # though its plain-text output is correct. Keep the text result
            # rather than losing the recognition entirely.
            plain_text = self._run_ocr(png_bytes, language, output_format="text")
            lines = _plain_text_lines(plain_text)
            warnings.append("当前语言包未返回逐字坐标，已返回纯文本结果")
        else:
            lines = []

        text = "\n".join(line.text for line in lines)
        if not text:
            warnings.append("没有识别到文字，试试更清晰或更大的图片")
        if any(0 < line.confidence < 55 for line in lines):
            warnings.append("部分文字置信度较低，可以尝试更清晰的图片")
        return EngineOutput(text=text, lines=lines, warnings=warnings, lang=language)

    def _run_ocr(self, png_bytes: bytes, language: str, output_format: str = "tsv") -> str:
        command = [self._command or "tesseract", "stdin", "stdout"]
        if self._tessdata:
            command.extend(["--tessdata-dir", self._tessdata])
        command.extend(
            [
                "-l",
                language,
                "--psm",
                str(self.settings.tesseract_psm),
            ]
        )
        if output_format == "tsv":
            command.append("tsv")
        try:
            process = subprocess.Popen(
                command,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
        except OSError as exc:
            raise EngineUnavailableError(
                "TESSERACT_UNAVAILABLE", f"无法启动 Tesseract: {exc}"
            ) from exc

        timed_out = {"value": False}

        def kill_process() -> None:
            timed_out["value"] = True
            try:
                process.kill()
            except OSError:
                pass

        timer = Timer(self.settings.ocr_timeout_seconds, kill_process)
        timer.daemon = True
        timer.start()
        try:
            if process.stdin is None:
                raise OcrEngineError("TESSERACT_ERROR", "Tesseract stdin 不可用")
            stream = getattr(process.stdin, "buffer", process.stdin)
            stream.write(png_bytes)
            process.stdin.close()

            stdout_bytes = _read_bytes(process.stdout)
            stderr_bytes = _read_bytes(process.stderr)
            process.wait()
        except (BrokenPipeError, OSError) as exc:
            process.kill()
            raise OcrEngineError("TESSERACT_ERROR", "Tesseract 进程通信失败") from exc
        finally:
            timer.cancel()

        stdout = (stdout_bytes or b"").decode("utf-8", errors="replace")
        stderr = (stderr_bytes or b"").decode("utf-8", errors="replace")
        if timed_out["value"]:
            raise OcrTimeoutError()
        if process.returncode != 0:
            logger.warning("Tesseract failed (code=%s): %s", process.returncode, stderr[:500])
            raise OcrEngineError("TESSERACT_ERROR", "Tesseract 识别失败，请检查语言包与图片格式")
        return stdout

    @staticmethod
    def _parse_tsv(tsv: str) -> List[_Word]:
        lines = [line for line in tsv.splitlines() if line.strip()]
        if not lines:
            return []
        header = lines[0].split("\t")
        if "text" not in header:
            return []
        words: List[_Word] = []
        for raw_line in lines[1:]:
            parts = raw_line.split("\t")
            if len(parts) < len(header):
                continue
            row = {header[index]: parts[index] for index in range(len(header))}
            try:
                level = int(row.get("level", "0"))
                if level != 5:
                    continue
                text = row.get("text", "").strip()
                if not text:
                    continue
                confidence = float(row.get("conf", "-1"))
                if confidence < 0:
                    continue
                words.append(
                    _Word(
                        text=text,
                        confidence=confidence,
                        left=int(row["left"]),
                        top=int(row["top"]),
                        width=int(row["width"]),
                        height=int(row["height"]),
                        block=int(row["block_num"]),
                        paragraph=int(row["par_num"]),
                        line=int(row["line_num"]),
                        word=int(row.get("word_num", "0")),
                    )
                )
            except (KeyError, TypeError, ValueError):
                continue
        return words

    @staticmethod
    def _group_lines(
        words: List[_Word],
        scale: float,
        image_size: Tuple[int, int],
        language: str,
    ) -> List[OcrLine]:
        if not words:
            return []
        groups: Dict[Tuple[int, int, int], List[_Word]] = {}
        for word in words:
            groups.setdefault((word.block, word.paragraph, word.line), []).append(word)

        lines: List[OcrLine] = []
        for key in sorted(groups):
            ordered = sorted(groups[key], key=lambda item: (item.word, item.left))
            text = _join_words([word.text for word in ordered], language)
            left = min(word.left for word in ordered)
            top = min(word.top for word in ordered)
            right = max(word.left + word.width for word in ordered)
            bottom = max(word.top + word.height for word in ordered)
            confidence = round(
                sum(word.confidence for word in ordered) / len(ordered),
                1,
            )
            lines.append(
                OcrLine(
                    text=text,
                    confidence=confidence,
                    box=_map_box(left, top, right - left, bottom - top, scale, image_size),
                )
            )
        return lines


def _plain_text_lines(text: str) -> List[OcrLine]:
    lines: List[OcrLine] = []
    for raw_line in text.splitlines():
        value = raw_line.strip()
        if not value:
            continue
        lines.append(
            OcrLine(
                text=value,
                confidence=0.0,
                box=Box(0, 0, 0, 0),
            )
        )
    return lines


def _read_bytes(stream: Optional[io.BufferedIOBase]) -> bytes:
    if stream is None:
        return b""
    buffer = getattr(stream, "buffer", None)
    if buffer is not None:
        return buffer.read()
    data = stream.read()
    return data.encode("utf-8", errors="replace") if isinstance(data, str) else data


def _join_words(words: Iterable[str], language: str) -> str:
    text = " ".join(words)
    if "chi_sim" in language:
        text = _CJK_SPACE_RE.sub("", text)
        text = _CJK_PUNCT_RE.sub("", text)
    return text


def _map_box(
    x: int,
    y: int,
    width: int,
    height: int,
    scale: float,
    image_size: Tuple[int, int],
) -> Box:
    image_width, image_height = image_size
    if scale <= 0:
        scale = 1.0
    left = max(0, min(image_width - 1, int(round(x / scale))))
    top = max(0, min(image_height - 1, int(round(y / scale))))
    right = max(left + 1, min(image_width, int(round((x + width) / scale))))
    bottom = max(top + 1, min(image_height, int(round((y + height) / scale))))
    return Box(left, top, right - left, bottom - top)
