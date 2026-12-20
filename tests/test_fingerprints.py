import pathlib
import sys
import tempfile
import unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "prusa_connect_rtsp"))
from fingerprints import resolve

class FingerprintTests(unittest.TestCase):
    def test_migration_rename_new_token(self):
        with tempfile.TemporaryDirectory() as d:
            pathlib.Path(d, "Printer_1.txt").write_text("a" * 40)
            self.assertEqual(resolve(d, "token1", "Printer 1"), "a" * 40)
            self.assertEqual(resolve(d, "token1", "Renamed"), "a" * 40)
            self.assertNotEqual(resolve(d, "token2", "Printer 1"), "a" * 40)
    def test_override(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(resolve(d, "token", "Name", "b" * 40), "b" * 40)
            self.assertEqual(resolve(d, "token", "New"), "b" * 40)
