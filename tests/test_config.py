import unittest

from pocket_ocr.config import Settings


class SettingsTest(unittest.TestCase):
    def test_defaults(self):
        settings = Settings.from_env(env={})
        self.assertEqual(settings.tesseract_psm, 6)
        self.assertEqual(settings.rate_limit_per_minute, 20)
        self.assertEqual(settings.max_image_bytes, 10 * 1024 * 1024)

    def test_paths_and_origins_are_parsed(self):
        settings = Settings.from_env(
            env={
                "CORS_ORIGINS": "https://a.example, https://b.example",
                "RATE_LIMIT_PER_MINUTE": "5",
                "MAX_IMAGE_MB": "4",
            }
        )
        self.assertEqual(
            settings.cors_origins, ("https://a.example", "https://b.example")
        )
        self.assertEqual(settings.rate_limit_per_minute, 5)
        self.assertEqual(settings.max_image_bytes, 4 * 1024 * 1024)

    def test_invalid_psm_is_rejected(self):
        with self.assertRaises(ValueError):
            Settings.from_env(env={"TESSERACT_PSM": "14"})

    def test_invalid_size_is_rejected(self):
        with self.assertRaises(ValueError):
            Settings.from_env(env={"MAX_IMAGE_MB": "0"})

    def test_negative_rate_limit_is_rejected(self):
        with self.assertRaises(ValueError):
            Settings.from_env(env={"RATE_LIMIT_PER_MINUTE": "-1"})


if __name__ == "__main__":
    unittest.main()
