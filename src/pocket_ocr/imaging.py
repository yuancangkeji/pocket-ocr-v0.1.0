"""Image loading and validation."""

from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO
from typing import Tuple

from PIL import Image, ImageOps, UnidentifiedImageError

from .config import Settings
from .errors import (
    ImageTooLargeError,
    ImageTooSmallError,
    InvalidImageError,
    UnsupportedImageError,
)

SUPPORTED_FORMATS = {"JPEG", "PNG", "BMP", "WEBP"}
MIN_DIMENSION = 8


@dataclass
class LoadedImage:
    image: Image.Image
    format: str
    width: int
    height: int
    size_bytes: int

    @property
    def content_type(self) -> str:
        return {
            "JPEG": "image/jpeg",
            "PNG": "image/png",
            "BMP": "image/bmp",
            "WEBP": "image/webp",
        }[self.format]


def _flatten_transparency(image: Image.Image) -> Image.Image:
    if image.mode in {"RGBA", "LA"} or (
        image.mode == "P" and "transparency" in image.info
    ):
        rgba = image.convert("RGBA")
        background = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
        return Image.alpha_composite(background, rgba).convert("RGB")
    if image.mode != "RGB":
        return image.convert("RGB")
    return image


def load_image(data: bytes, settings: Settings) -> LoadedImage:
    if not data:
        raise InvalidImageError("图片内容为空")
    if len(data) > settings.max_image_bytes:
        raise ImageTooLargeError(settings.max_image_mb)

    try:
        image = Image.open(BytesIO(data))
        image_format = (image.format or "").upper()
        if image_format not in SUPPORTED_FORMATS:
            raise UnsupportedImageError("仅支持 JPG、PNG、BMP、WebP 图片")
        if getattr(image, "is_animated", False):
            raise UnsupportedImageError("仅支持静态图片")
        width, height = image.size
        if width * height > settings.max_image_pixels:
            raise ImageTooLargeError(settings.max_image_mb)
        image.load()
    except UnsupportedImageError:
        raise
    except Image.DecompressionBombError as exc:
        raise ImageTooLargeError(settings.max_image_mb) from exc
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise InvalidImageError("无法读取图片，文件可能已损坏") from exc

    if width < MIN_DIMENSION or height < MIN_DIMENSION:
        raise ImageTooSmallError()

    image = ImageOps.exif_transpose(image)
    image = _flatten_transparency(image)
    width, height = image.size
    return LoadedImage(
        image=image,
        format=image_format,
        width=width,
        height=height,
        size_bytes=len(data),
    )


def prepare_for_tesseract(image: Image.Image, max_side: int) -> Tuple[Image.Image, float]:
    """Upscale small text and cap huge images for a predictable runtime."""

    original_width = image.width
    work = ImageOps.autocontrast(image.convert("L"))
    scale = 1.0
    if max(work.size) < 1400:
        scale = 2.0
        work = work.resize(
            (max(1, int(work.width * scale)), max(1, int(work.height * scale))),
            Image.LANCZOS,
        )
    if max(work.size) > max_side:
        factor = max_side / max(work.size)
        work = work.resize(
            (max(1, int(work.width * factor)), max(1, int(work.height * factor))),
            Image.LANCZOS,
        )
        scale *= factor
    return work, work.width / original_width if original_width else 1.0
