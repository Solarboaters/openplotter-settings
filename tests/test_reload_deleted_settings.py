import configparser
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from openplotterSettings.conf import Conf


class ReloadSettingsTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "openplotter.conf"
        self.path.write_text(
            "[DEFAULT]\nmode = old\n[OLD]\nkey = old\n"
            "[TEST]\nremoved = old\nkeep = first\n"
        )
        self.config = Conf.__new__(Conf)
        self.config.conf_file = str(self.path)
        self.config.data_conf = configparser.ConfigParser()
        self.config.read()

    def test_removed_option_is_not_resurrected(self):
        self.path.write_text("[TEST]\nkeep = second\n")
        self.assertEqual(self.config.get("TEST", "removed"), "")
        self.assertEqual(self.config.get("TEST", "keep"), "second")
        self.assertNotIn("removed = old", self.path.read_text())

    def test_removed_section_stays_removed_on_write(self):
        self.path.write_text("[TEST]\nkeep = second\n")
        self.config.set("TEST", "new", "value")
        saved = self.path.read_text()
        self.assertNotIn("[OLD]", saved)
        self.assertIn("keep = second", saved)
        self.assertIn("new = value", saved)

    def test_removed_default_stays_removed_on_write(self):
        self.path.write_text("[TEST]\nkeep = second\n")
        self.config.set("TEST", "new", "value")
        self.assertNotIn("mode", self.path.read_text())

    def test_failed_read_does_not_overwrite_settings(self):
        original = self.path.read_bytes()
        real_open = open

        def deny_read(path, mode="r", *args, **kwargs):
            if path == self.config.conf_file and mode == "r":
                raise PermissionError(path)
            return real_open(path, mode, *args, **kwargs)

        # Deny reads only. An accidental write must still reach the file.
        with patch("builtins.open", deny_read):
            self.assertEqual(self.config.get("TEST", "keep"), "first")
            with self.assertRaises(PermissionError):
                self.config.get("TEST", "unknown")
            with self.assertRaises(PermissionError):
                self.config.set("TEST", "keep", "changed")
        self.assertEqual(self.path.read_bytes(), original)
        self.path.write_text("[TEST]\nkeep = recovered\n")
        self.assertEqual(self.config.get("TEST", "keep"), "recovered")

    def test_empty_or_missing_file_drops_old_settings(self):
        for missing in (False, True):
            with self.subTest(missing=missing):
                self.path.write_text("[OLD]\nkey = old\n")
                self.config.read()
                if missing:
                    self.path.unlink()
                else:
                    self.path.write_text("")
                self.config.set("TEST", "new", "value")
                self.assertNotIn("[OLD]", self.path.read_text())
                self.assertEqual(self.config.get("TEST", "new"), "value")

    def test_invalid_file_does_not_replace_last_good_settings(self):
        invalid = "[TEST]\nkeep = partial\nbroken\n"
        self.path.write_text(invalid)
        with self.assertRaises(configparser.ParsingError):
            self.config.set("TEST", "keep", "changed")
        self.assertEqual(self.config.data_conf.get("TEST", "keep"), "first")
        self.assertEqual(self.path.read_text(), invalid)


if __name__ == "__main__":
    unittest.main()
