import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from pocket_ocr.cli import main
from pocket_ocr.template_engine import discover_font_paths

from .helpers import make_text_image


@unittest.skipUnless(discover_font_paths(), "No usable font installed")
class CliTest(unittest.TestCase):
    def test_glyph_json_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "letters.png"
            make_text_image("HELLO 123", image_size=(900, 160)).save(path)
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                code = main([str(path), "--mode", "glyphs", "--json"])
        self.assertEqual(code, 0)
        self.assertIn('"engine": "template"', output.getvalue())
        self.assertIn('"HELLO 123"', output.getvalue())

    def test_missing_file_returns_error(self):
        output = io.StringIO()
        with contextlib.redirect_stderr(output):
            code = main(["does-not-exist.png", "--mode", "glyphs"])
        self.assertEqual(code, 2)
        self.assertIn("读取图片失败", output.getvalue())


if __name__ == "__main__":
    unittest.main()
