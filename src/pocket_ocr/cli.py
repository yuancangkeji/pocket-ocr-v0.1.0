"""Command-line interface.

Examples:
    pocket-ocr examples/sample.png
    pocket-ocr examples/sample.png --mode glyphs --json
    pocket-ocr examples/sample.png --mode text --lang chi_sim+eng
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Optional, Sequence

from . import __version__
from .config import Settings
from .errors import AppError
from .imaging import load_image
from .service import OcrService, VALID_MODES
from .tesseract_engine import TesseractOcrEngine
from .template_engine import TemplateOcrEngine


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pocket-ocr",
        description="本地 OCR：识别图片中的文字、印刷字母和数字，不调用云 API。",
    )
    parser.add_argument("image", type=Path, help="图片路径（JPG / PNG / BMP / WebP）")
    parser.add_argument(
        "--mode",
        choices=sorted(VALID_MODES),
        default="auto",
        help="auto：优先 Tesseract；text：通用文字；glyphs：内置字母模板",
    )
    parser.add_argument(
        "--lang",
        default="auto",
        help="Tesseract 语言：auto / eng / chi_sim / chi_sim+eng",
    )
    parser.add_argument("--json", action="store_true", help="输出完整 JSON")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def _print_human(result) -> None:
    print(f"引擎    {result.engine} ({result.mode})")
    print(f"语言    {result.lang}")
    print(f"图片    {result.width}×{result.height}")
    print(f"耗时    {result.elapsed_ms} ms")
    print()
    if result.text:
        print(result.text)
    else:
        print("（没有识别到文字）")
    if result.warnings:
        print()
        for warning in result.warnings:
            print(f"提示：{warning}")


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        settings = Settings.from_env()
        loaded = load_image(args.image.read_bytes(), settings)
        service = OcrService(
            text_engine=TesseractOcrEngine(settings),
            glyph_engine=TemplateOcrEngine(settings),
        )
        result = service.recognize(loaded, mode=args.mode, lang=args.lang)
    except AppError as exc:
        print(f"错误：{exc.message}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"读取图片失败：{exc}", file=sys.stderr)
        return 2

    if args.json:
        payload = result.to_dict()
        payload["filename"] = args.image.name
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        _print_human(result)
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
