"""FastAPI application."""

from __future__ import annotations

import logging
import re
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator, Optional

from fastapi import FastAPI, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

from . import __version__
from .config import Settings
from .errors import AppError, ImageTooLargeError, RateLimitError
from .imaging import LoadedImage, load_image
from .models import OcrResponse
from .ratelimit import SlidingWindowLimiter
from .service import OcrService, VALID_MODES
from .tesseract_engine import TesseractOcrEngine
from .template_engine import TemplateOcrEngine

logger = logging.getLogger(__name__)

WEB_DIR = Path(__file__).resolve().parent / "web"
_IMAGE_MEDIA_TYPES = ("image/jpeg", "image/png", "image/bmp", "image/webp")


def _sanitize_filename(raw: str, extension: str = "png") -> str:
    name = (raw or "").replace("\\", "/").split("/")[-1].strip()
    name = re.sub(r"[^\w.\-()\[\] \u4e00-\u9fff]", "_", name)
    name = name[:120].strip(" .")
    return name or f"upload.{extension}"


def _client_key(request: Request, trust_proxy_headers: bool) -> str:
    if trust_proxy_headers:
        forwarded = request.headers.get("x-forwarded-for", "")
        if forwarded:
            return forwarded.split(",")[0].strip() or "unknown"
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def _error_payload(request: Request, exc: AppError) -> dict:
    return {
        "error": {
            "code": exc.code,
            "message": exc.message,
            "request_id": getattr(request.state, "request_id", ""),
        }
    }


def create_app(
    settings: Optional[Settings] = None,
    text_engine: Optional[TesseractOcrEngine] = None,
    glyph_engine: Optional[TemplateOcrEngine] = None,
) -> FastAPI:
    settings = settings or Settings.from_env()
    text_engine = text_engine or TesseractOcrEngine(settings)
    glyph_engine = glyph_engine or TemplateOcrEngine(settings)
    service = OcrService(text_engine, glyph_engine)
    limiter = SlidingWindowLimiter(settings.rate_limit_per_minute)
    logging.getLogger("pocket_ocr").setLevel(settings.log_level)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        status = text_engine.status()
        logger.info(
            "PocketOCR %s started (tesseract=%s, fonts=%s)",
            __version__,
            status.available,
            glyph_engine.status().fonts,
        )
        yield

    app = FastAPI(
        title="PocketOCR",
        version=__version__,
        description=(
            "本地 OCR：Tesseract 识别中英文文字，自研模板引擎识别清晰的印刷字母与数字。"
            "不调用任何云 API。"
        ),
        lifespan=lifespan,
        contact={"name": "PocketOCR contributors"},
        license_info={"name": "MIT"},
    )
    app.state.settings = settings
    app.state.text_engine = text_engine
    app.state.glyph_engine = glyph_engine
    app.state.service = service
    app.state.limiter = limiter

    if settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=list(settings.cors_origins),
            allow_methods=["GET", "POST"],
            allow_headers=["Content-Type", "X-Filename"],
            expose_headers=["X-Request-ID"],
            max_age=600,
        )

    @app.middleware("http")
    async def request_context(request: Request, call_next):
        request.state.request_id = uuid.uuid4().hex[:12]
        response = await call_next(request)
        response.headers["X-Request-ID"] = request.state.request_id
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        response.headers.setdefault("X-Frame-Options", "DENY")
        if not request.url.path.startswith(("/docs", "/redoc", "/openapi.json")):
            response.headers.setdefault(
                "Content-Security-Policy",
                "default-src 'self'; "
                "img-src 'self' data: blob:; "
                "style-src 'self' 'unsafe-inline'; "
                "script-src 'self'; "
                "connect-src 'self'; "
                "font-src 'self'; "
                "frame-ancestors 'none'; "
                "base-uri 'self'; "
                "form-action 'self'",
            )
        if request.url.path.startswith("/api/"):
            response.headers.setdefault("Cache-Control", "no-store")
        content_type = response.headers.get("content-type", "")
        if request.url.path.startswith("/static/") and "charset=" not in content_type:
            if content_type in {"application/javascript", "text/css", "image/svg+xml"}:
                response.headers["Content-Type"] = f"{content_type}; charset=utf-8"
        return response

    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, exc: AppError):
        headers = {}
        if exc.retry_after:
            headers["Retry-After"] = str(exc.retry_after)
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_payload(request, exc),
            headers=headers,
            media_type="application/json; charset=utf-8",
        )

    @app.get("/api/health", tags=["system"], summary="Engines and runtime status")
    async def health() -> dict:
        t_status = text_engine.status()
        g_status = glyph_engine.status()
        return {
            "status": "ok",
            "version": __version__,
            "mode": "auto",
            "engine_default": "text" if t_status.available else "glyphs",
            "tesseract": {
                "available": t_status.available,
                "version": t_status.version,
                "languages": t_status.languages,
                "reason": t_status.reason,
            },
            "template": {
                "available": g_status.available,
                "fonts": g_status.fonts,
                "charset_size": g_status.charset_size,
                "reason": g_status.reason,
            },
            "max_image_bytes": settings.max_image_bytes,
        }

    @app.post(
        "/api/ocr",
        tags=["ocr"],
        summary="Recognize text or printed glyphs",
        openapi_extra={
            "requestBody": {
                "required": True,
                "content": {
                    media_type: {"schema": {"type": "string", "format": "binary"}}
                    for media_type in _IMAGE_MEDIA_TYPES
                },
            }
        },
        responses={
            200: {"description": "Recognized text, lines, and optional glyph boxes"},
            413: {"description": "Image is too large"},
            415: {"description": "Unsupported image"},
            429: {"description": "Rate limit exceeded"},
            503: {"description": "Requested local engine is unavailable"},
            504: {"description": "OCR timed out"},
        },
    )
    async def ocr(
        request: Request,
        mode: str = Query(default="auto", description="auto | text | glyphs"),
        lang: str = Query(default="auto", description="auto | eng | chi_sim | chi_sim+eng"),
        filename: str = Query(default="", max_length=200, description="Original filename"),
    ) -> JSONResponse:
        if mode not in VALID_MODES:
            raise AppError(422, "INVALID_MODE", "mode 必须是 auto、text 或 glyphs")

        allowed, retry_after = limiter.hit(
            _client_key(request, settings.trust_proxy_headers)
        )
        if not allowed:
            raise RateLimitError(retry_after)

        content_length = request.headers.get("content-length")
        if content_length:
            try:
                declared_length = int(content_length)
            except ValueError as exc:
                raise AppError(400, "INVALID_REQUEST", "Content-Length 无效") from exc
            if declared_length > settings.max_image_bytes:
                raise ImageTooLargeError(settings.max_image_mb)

        declared_type = (
            request.headers.get("content-type", "").split(";")[0].strip().lower()
        )
        if declared_type and declared_type != "application/octet-stream":
            if not declared_type.startswith("image/"):
                raise AppError(
                    415,
                    "UNSUPPORTED_CONTENT_TYPE",
                    "请使用图片 Content-Type 上传，例如 image/png",
                )

        body = bytearray()
        async for chunk in request.stream():
            body.extend(chunk)
            if len(body) > settings.max_image_bytes:
                raise ImageTooLargeError(settings.max_image_mb)

        loaded: LoadedImage = load_image(bytes(body), settings)
        safe_filename = _sanitize_filename(
            filename or request.headers.get("x-filename", ""),
            loaded.format.lower(),
        )

        result: OcrResponse = await run_in_threadpool(
            service.recognize,
            loaded,
            mode,
            lang,
        )
        logger.info(
            "OCR %s engine=%s mode=%s size=%sx%s",
            result.request_id,
            result.engine,
            result.mode,
            result.width,
            result.height,
        )
        payload = result.to_dict()
        payload["filename"] = safe_filename
        return JSONResponse(
            content=payload,
            headers={"Cache-Control": "no-store"},
            media_type="application/json; charset=utf-8",
        )

    @app.get("/", include_in_schema=False)
    async def index() -> FileResponse:
        return FileResponse(WEB_DIR / "index.html")

    app.mount("/static", StaticFiles(directory=str(WEB_DIR)), name="static")
    return app


app = create_app()
