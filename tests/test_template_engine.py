import unittest

from pocket_ocr.config import Settings
from pocket_ocr.models import Box, OcrChar
from pocket_ocr.template_engine import (
    TemplateOcrEngine,
    _apply_numeric_context,
    _detect_spaces,
    discover_font_paths,
)

from .helpers import make_text_image


@unittest.skipUnless(discover_font_paths(), "No usable font installed")
class TemplateEngineTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = TemplateOcrEngine(Settings())

    def test_status_has_fonts_and_charset(self):
        status = self.engine.status()
        self.assertTrue(status.available)
        self.assertGreater(status.fonts, 0)
        self.assertGreater(status.charset_size, 60)

    def test_recognizes_printed_letters_and_digits(self):
        image = make_text_image("HELLO WORLD\nPOCKET 2026")
        result = self.engine.recognize(image)
        self.assertIn("HELLO WORLD", result.text)
        self.assertIn("2026", result.text)
        self.assertTrue(result.lines)
        self.assertGreater(result.lines[0].confidence, 0)

    def test_boxes_stay_inside_image(self):
        image = make_text_image("ABC 123")
        result = self.engine.recognize(image)
        for line in result.lines:
            self.assertGreaterEqual(line.box.x, 0)
            self.assertGreaterEqual(line.box.y, 0)
            self.assertLessEqual(line.box.x + line.box.width, image.width)
            self.assertLessEqual(line.box.y + line.box.height, image.height)

    def test_word_gap_detection(self):
        # Two small gaps and one large gap: only the large one is a space.
        flags = _detect_spaces([9, 11, 36, 10], [50, 50, 50, 50], median_height=80)
        self.assertEqual(flags, [False, False, True, False])

    def test_numeric_context_does_not_cross_spaces(self):
        chars = [
            OcrChar("o", 80.0, Box(0, 0, 10, 10)),
            OcrChar("1", 80.0, Box(20, 0, 10, 10)),
        ]
        _apply_numeric_context(chars, [False, True])
        self.assertEqual(chars[0].char, "o")

    def test_numeric_context_inside_number(self):
        chars = [
            OcrChar("l", 80.0, Box(0, 0, 10, 10)),
            OcrChar("2", 80.0, Box(20, 0, 10, 10)),
            OcrChar("3", 80.0, Box(40, 0, 10, 10)),
        ]
        _apply_numeric_context(chars, [False, False, False])
        self.assertEqual(chars[0].char, "1")


if __name__ == "__main__":
    unittest.main()
