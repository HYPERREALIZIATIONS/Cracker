"""Tests for report export and reversible config edits (no network needed)."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from steam_helper import backup, config_edit, report


class TestReport(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_export_markdown_and_json(self):
        folder_info = {
            "path": "/games/cs",
            "size_bytes": 1024,
            "size_human": "1.0 KB",
            "file_count": 3,
            "dir_count": 1,
            "config_files": ["settings.ini"],
        }
        steam_info = {
            "appid": 10,
            "name": "Counter-Strike",
            "dlc": [100],
            "dlc_details": [{"appid": 100, "name": "DLC 100"}],
            "genres": ["Action"],
        }
        rec = report.build_record(
            folder_info=folder_info, steam_info=steam_info, appid_source="appmanifest",
            backup_dir="/backups/xyz",
        )
        md = Path(self.tmp) / "r.md"
        js = Path(self.tmp) / "r.json"
        report.export_markdown(rec, md)
        report.export_json(rec, js)
        md_text = md.read_text(encoding="utf-8")
        self.assertIn("Counter-Strike", md_text)
        self.assertIn("DLC 100", md_text)
        self.assertIn("does NOT", md_text)
        data = json.loads(js.read_text(encoding="utf-8"))
        self.assertEqual(data["steam"]["appid"], 10)
        self.assertEqual(data["folder"]["file_count"], 3)


class TestConfigEdit(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.base = Path(self.tmp) / "game"
        self.base.mkdir()
        (self.base / "settings.ini").write_text("[a]\nx=1\n", encoding="utf-8")
        self.backup_root = Path(self.tmp) / "backups"

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_edit_and_undo(self):
        # Edit is allowed (ini is a config file).
        self.assertTrue(config_edit.can_edit(self.base / "settings.ini"))
        info = config_edit.edit_config_text(
            str(self.base), "settings.ini", "[a]\nx=2\n", str(self.backup_root)
        )
        self.assertEqual((self.base / "settings.ini").read_text(encoding="utf-8"), "[a]\nx=2\n")
        # Backup exists and manifest written.
        backups = backup.list_backups(self.backup_root)
        self.assertEqual(len(backups), 1)
        # Undo restores original content.
        config_edit.undo_edit(info["backup_dir"], "settings.ini", str(self.base))
        self.assertEqual((self.base / "settings.ini").read_text(encoding="utf-8"), "[a]\nx=1\n")

    def test_refuses_protected_file(self):
        exe = self.base / "game.exe"
        exe.write_text("binary", encoding="utf-8")
        with self.assertRaises(ValueError):
            config_edit.edit_config_text(str(self.base), "game.exe", "x", str(self.backup_root))


if __name__ == "__main__":
    unittest.main()
