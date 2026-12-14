import shutil
import unittest

from pocket_ocr.config import Settings
from pocket_ocr.models import Box
from pocket_ocr.template_engine import discover_font_paths
from pocket_ocr.tesseract_engine import TesseractOcrEngine, _join_words

from .helpers import make_text_image

TSV = """level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext
1\t1\t0\t0\t0\t0\t0\t0\t300\t120\t-1\t
5\t1\t1\t1\t1\t1\t20\t20\t80\t30\t92\tHELLO
5\t1\t1\t1\t1\t2\t110\t20\t80\t30\t88\tWORLD
5\t1\t1\t1\t2\t1\t20\t60\t120\t30\t90\tPOCKET
5\t1\t1\t1\t2\t2\t150\t60\t80\t30\t80\t2026
"""


class TesseractParserTest(unittest.TestCase):
    def test_parse_and_group_tsv(self):
        words = TesseractOcrEngine._parse_tsv(TSV)
        self.assertEqual(len(words), 4)
        lines = TesseractOcrEngine._group_lines(words, 1.0, (320, 140), "eng")
        self.assertEqual([line.text for line in lines], ["HELLO WORLD", "POCKET 2026"])
        self.assertEqual(lines[0].confidence, 90.0)
        self.assertEqual(lines[0].box, Box(20, 20, 170, 30))
        self.assertEqual(lines[1].box, Box(20, 60, 210, 30))

    def test_empty_tsv(self):
        self.assertEqual(TesseractOcrEngine._parse_tsv(""), [])

    def test_chinese_join_removes_cjk_spaces(self):
        self.assertEqual(_join_words(["你", "好", "世", "界"], "chi_sim"), "你好世界")

    def test_mixed_join_keeps_latin_spaces(self):
        self.assertEqual(_join_words(["Hello", "世界"], "chi_sim+eng"), "Hello 世界")

    def test_parse_languages(self):
        output = "List of available languages (3):\neng\nchi_sim\nosd\n"
        self.assertEqual(
            TesseractOcrEngine._parse_languages(output), ["chi_sim", "eng", "osd"]
        )


@unittest.skipUnless(
    shutil.which("tesseract") and discover_font_paths(),
    "Tesseract or test font is not installed",
)
class TesseractIntegrationTest(unittest.TestCase):
    def test_real_english_ocr_if_data_is_available(self):
        engine = TesseractOcrEngine(Settings())
        if not engine.status().available:
            self.skipTest("Tesseract language data unavailable")
        image = make_text_image("HELLO 123")
        result = engine.recognize(image, "eng")
        self.assertIn("HELLO", result.text)
        self.assertIn("123", result.text)


if __name__ == "__main__":
    unittest.main()
