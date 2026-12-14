"""Expected application errors."""

from __future__ import annotations

from typing import Optional


class AppError(Exception):
    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        retry_after: Optional[int] = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.retry_after = retry_after


class InvalidImageError(AppError):
    def __init__(self, message: str) -> None:
        super().__init__(415, "INVALID_IMAGE", message)


class UnsupportedImageError(AppError):
    def __init__(self, message: str) -> None:
        super().__init__(415, "UNSUPPORTED_IMAGE", message)


class ImageTooLargeError(AppError):
    def __init__(self, max_mb: float) -> None:
        super().__init__(413, "IMAGE_TOO_LARGE", f"图片不能超过 {max_mb:g} MB")


class ImageTooSmallError(AppError):
    def __init__(self) -> None:
        super().__init__(422, "IMAGE_TOO_SMALL", "图片至少需要 8×8 像素")


class EngineUnavailableError(AppError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(503, code, message)


class OcrTimeoutError(AppError):
    def __init__(self) -> None:
        super().__init__(504, "OCR_TIMEOUT", "识别超时，请尝试更小的图片")


class OcrEngineError(AppError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(500, code, message)


class RateLimitError(AppError):
    def __init__(self, retry_after: int) -> None:
        super().__init__(
            429,
            "RATE_LIMITED",
            f"请求过于频繁，请 {retry_after} 秒后再试",
            retry_after=retry_after,
        )
