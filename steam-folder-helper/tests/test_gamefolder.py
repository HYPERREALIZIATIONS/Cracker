"""Tests for folder scanning and AppID detection (no network needed)."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from steam_helper import gamefolder


class TestAcfParsing(unittest.TestCase):
    def test_parse_acf(self):
        text = '''
"AppState"
{
    "appid" "10"
    "name" "Counter-Strike"
    "something"
    {
        "nested" "yes"
    }
}
'''
        data = gamefolder.parse_acf(text)
        appstate = data["AppState"]
        self.assertEqual(appstate["appid"], "10")
        self.assertEqual(appstate["name"], "Counter-Strike")
        self.assertEqual(appstate["something"]["nested"], "yes")


class TestFolderScan(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        base = Path(self.tmp) / "game"
        base.mkdir()
        (base / "game.exe").write_text("binary", encoding="utf-8")
        (base / "settings.ini").write_text("[x]\ny=1", encoding="utf-8")
        sub = base / "data"
        sub.mkdir()
        (sub / "save.cfg").write_text("hp=10", encoding="utf-8")
        (sub / "readme.txt").write_text("notes", encoding="utf-8")

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_scan_counts_and_config(self):
        base = Path(self.tmp) / "game"
        info = gamefolder.scan_folder(str(base))
        self.assertEqual(info["file_count"], 4)
        self.assertIn("settings.ini", info["config_files"])
        self.assertIn(os.path.join("data", "save.cfg"), info["config_files"])
        self.assertIn(os.path.join("data", "readme.txt"), info["config_files"])
        self.assertNotIn("game.exe", info["config_files"])
        self.assertTrue(info["size_bytes"] > 0)
        self.assertIn("size_human", info)

    def test_is_editable(self):
        base = Path(self.tmp) / "game"
        self.assertTrue(gamefolder.is_editable(base / "settings.ini"))
        self.assertFalse(gamefolder.is_editable(base / "game.exe"))

    def test_detect_appid(self):
        base = Path(self.tmp) / "game"
        (base / "appmanifest_123.acf").write_text(
            '"AppState"\n{\n    "appid" "123"\n    "name" "My Game"\n}\n',
            encoding="utf-8",
        )
        detected = gamefolder.detect_appid_from_folder(str(base))
        self.assertIsNotNone(detected)
        self.assertEqual(detected["appid"], 123)
        self.assertEqual(detected["name"], "My Game")


if __name__ == "__main__":
    unittest.main()
