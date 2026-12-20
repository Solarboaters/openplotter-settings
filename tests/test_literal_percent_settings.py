import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from openplotterSettings.conf import Conf


class PercentSettingsTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "openplotter.conf"
        self.path.write_text("[GENERAL]\nlang = en\n")

    def load_settings(self):
        # Redirect the initial read before touching any real user settings.
        with (
            mock.patch.dict("os.environ", {"USER": "boat"}),
            mock.patch("os.path.exists", return_value=True),
            mock.patch.object(Conf, "read"),
        ):
            config = Conf()
        config.conf_file = str(self.path)
        config.read()
        return config

    def test_literal_values_round_trip(self):
        config = self.load_settings()
        for value in ("50%", "100% ready", "%(missing)s", "plain"):
            with self.subTest(value=value):
                config.set("TEST", "label", value)
                self.assertEqual(config.get("TEST", "label"), value)
                self.assertEqual(self.load_settings().get("TEST", "label"), value)

    def test_startup_sound_keeps_literal_language_reference(self):
        # A matching option would silently change the filename on interpolation.
        path = "/sounds/%(lang)s.mp3"
        self.load_settings().set("GENERAL", "play", path)
        self.assertEqual(self.load_settings().get("GENERAL", "play"), path)
        self.load_settings().set("GENERAL", "lang", "es")
        self.assertEqual(self.load_settings().get("GENERAL", "play"), path)

    def test_existing_double_percent_survives_unrelated_edit(self):
        self.path.write_text("[GENERAL]\nplay = /sounds/50%%.mp3\n")
        config = self.load_settings()
        self.assertEqual(config.get("GENERAL", "play"), "/sounds/50%%.mp3")
        config.set("GENERAL", "lang", "en")
        self.assertEqual(self.load_settings().get("GENERAL", "play"), "/sounds/50%%.mp3")


if __name__ == "__main__":
    unittest.main()
