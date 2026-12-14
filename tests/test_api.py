import unittest

from fastapi.testclient import TestClient

from pocket_ocr.api import create_app
from pocket_ocr.config import Settings

from .fakes import FakeGlyphEngine, FakeTextEngine
from .helpers import make_gif_bytes, make_png_bytes


def make_client(
    text_available: bool = True,
    glyph_available: bool = True,
    rate_limit: int = 0,
) -> TestClient:
    settings = Settings(rate_limit_per_minute=rate_limit)
    app = create_app(
        settings=settings,
        text_engine=FakeTextEngine(available=text_available),
        glyph_engine=FakeGlyphEngine(available=glyph_available),
    )
    return TestClient(app)


class ApiTest(unittest.TestCase):
    def setUp(self):
        self.client = make_client()

    def test_health(self):
        response = self.client.get("/api/health")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertTrue(body["tesseract"]["available"])
        self.assertTrue(body["template"]["available"])
        self.assertEqual(body["max_image_bytes"], 10 * 1024 * 1024)

    def test_index_and_sample(self):
        index = self.client.get("/")
        self.assertEqual(index.status_code, 200)
        self.assertIn("PocketOCR", index.content.decode("utf-8"))
        sample = self.client.get("/static/sample.png")
        self.assertEqual(sample.status_code, 200)
        self.assertEqual(sample.headers["content-type"], "image/png")

    def test_text_recognition(self):
        response = self.client.post(
            "/api/ocr?mode=text&filename=note.png",
            content=make_png_bytes(),
            headers={"Content-Type": "image/png"},
        )
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["engine"], "tesseract")
        self.assertEqual(body["mode"], "text")
        self.assertEqual(body["filename"], "note.png")
        self.assertEqual(body["text"], "Hello OCR")
        self.assertEqual(body["lines"][0]["confidence"], 91.5)

    def test_glyph_recognition(self):
        response = self.client.post(
            "/api/ocr?mode=glyphs",
            content=make_png_bytes(),
            headers={"Content-Type": "image/png"},
        )
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["engine"], "template")
        self.assertEqual(body["mode"], "glyphs")
        self.assertEqual(body["text"], "ABC 123")
        self.assertEqual(body["lines"][0]["chars"][0]["char"], "A")

    def test_auto_prefers_tesseract(self):
        response = self.client.post(
            "/api/ocr?mode=auto",
            content=make_png_bytes(),
            headers={"Content-Type": "image/png"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["engine"], "tesseract")

    def test_auto_falls_back_to_glyphs(self):
        client = make_client(text_available=False)
        response = client.post(
            "/api/ocr?mode=auto",
            content=make_png_bytes(),
            headers={"Content-Type": "image/png"},
        )
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["engine"], "template")
        self.assertTrue(any("内置" in warning for warning in body["warnings"]))

    def test_text_unavailable_returns_503(self):
        client = make_client(text_available=False)
        response = client.post(
            "/api/ocr?mode=text",
            content=make_png_bytes(),
            headers={"Content-Type": "image/png"},
        )
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["error"]["code"], "TESSERACT_UNAVAILABLE")

    def test_invalid_mode(self):
        response = self.client.post(
            "/api/ocr?mode=magic",
            content=make_png_bytes(),
            headers={"Content-Type": "image/png"},
        )
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["error"]["code"], "INVALID_MODE")

    def test_filename_is_sanitized(self):
        response = self.client.post(
            "/api/ocr?filename=..%2F..%2Fevil.png",
            content=make_png_bytes(),
            headers={"Content-Type": "image/png"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["filename"], "evil.png")

    def test_empty_body(self):
        response = self.client.post(
            "/api/ocr",
            content=b"",
            headers={"Content-Type": "image/png"},
        )
        self.assertEqual(response.status_code, 415)
        self.assertEqual(response.json()["error"]["code"], "INVALID_IMAGE")

    def test_gif_is_rejected(self):
        response = self.client.post(
            "/api/ocr",
            content=make_gif_bytes(),
            headers={"Content-Type": "image/gif"},
        )
        self.assertEqual(response.status_code, 415)
        self.assertEqual(response.json()["error"]["code"], "UNSUPPORTED_IMAGE")

    def test_plain_text_is_rejected(self):
        response = self.client.post(
            "/api/ocr",
            content=b"hello",
            headers={"Content-Type": "text/plain"},
        )
        self.assertEqual(response.status_code, 415)
        self.assertEqual(response.json()["error"]["code"], "UNSUPPORTED_CONTENT_TYPE")

    def test_oversized_body(self):
        response = self.client.post(
            "/api/ocr",
            content=b"x" * (10 * 1024 * 1024 + 1),
            headers={"Content-Type": "application/octet-stream"},
        )
        self.assertEqual(response.status_code, 413)

    def test_missing_engines_health(self):
        client = make_client(text_available=False, glyph_available=False)
        body = client.get("/api/health").json()
        self.assertFalse(body["tesseract"]["available"])
        self.assertFalse(body["template"]["available"])

    def test_invalid_content_length(self):
        response = self.client.post(
            "/api/ocr",
            content=make_png_bytes(),
            headers={"Content-Type": "image/png", "Content-Length": "nope"},
        )
        self.assertEqual(response.status_code, 400)


class RateLimitTest(unittest.TestCase):
    def test_second_request_is_limited(self):
        client = make_client(rate_limit=1)
        headers = {"Content-Type": "image/png"}
        first = client.post("/api/ocr", content=make_png_bytes(), headers=headers)
        second = client.post("/api/ocr", content=make_png_bytes(), headers=headers)
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 429)
        self.assertIn("retry-after", second.headers)


if __name__ == "__main__":
    unittest.main()
