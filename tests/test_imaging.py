import io
import unittest

from PIL import Image

from pocket_ocr.config import Settings
from pocket_ocr.errors import (
    ImageTooLargeError,
    ImageTooSmallError,
    InvalidImageError,
    UnsupportedImageError,
)
from pocket_ocr.imaging import load_image

from .helpers import make_gif_bytes, make_png_bytes


class ImagingTest(unittest.TestCase):
    def setUp(self):
        self.settings = Settings()

    def test_loads_png(self):
        loaded = load_image(make_png_bytes(120, 80), self.settings)
        self.assertEqual((loaded.width, loaded.height), (120, 80))
        self.assertEqual(loaded.format, "PNG")
        self.assertEqual(loaded.content_type, "image/png")

    def test_rejects_gif(self):
        with self.assertRaises(UnsupportedImageError):
            load_image(make_gif_bytes(), self.settings)

    def test_rejects_too_small(self):
        buffer = io.BytesIO()
        Image.new("RGB", (4, 4), "white").save(buffer, "PNG")
        with self.assertRaises(ImageTooSmallError):
            load_image(buffer.getvalue(), self.settings)

    def test_rejects_too_large(self):
        settings = Settings(max_image_mb=0.00001)
        with self.assertRaises(ImageTooLargeError):
            load_image(make_png_bytes(200, 200), settings)

    def test_flattens_transparent_images(self):
        buffer = io.BytesIO()
        Image.new("RGBA", (40, 40), (0, 0, 0, 0)).save(buffer, "PNG")
        loaded = load_image(buffer.getvalue(), self.settings)
        self.assertEqual(loaded.image.mode, "RGB")
        self.assertEqual(loaded.image.getpixel((0, 0)), (255, 255, 255))

    def test_rejects_corrupt_data(self):
        with self.assertRaises(InvalidImageError):
            load_image(b"not an image at all", self.settings)


if __name__ == "__main__":
    unittest.main()
