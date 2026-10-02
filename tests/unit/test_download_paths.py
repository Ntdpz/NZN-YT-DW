import sys
import unittest
import tempfile
import json
from pathlib import Path
from unittest.mock import patch

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "src"))
from yt_dw.services.download_paths import resolve_download_folder


class DownloadPathTests(unittest.TestCase):
    def setUp(self):
        self.root = Path("D:/YT-DW")
        self.downloads = "D:/User Downloads"
        self.location = patch("yt_dw.services.download_paths.QStandardPaths.writableLocation", return_value=self.downloads)
        self.location.start()
        self.addCleanup(self.location.stop)

    def test_fresh_and_legacy_defaults_use_os_downloads(self):
        for settings in ({}, {"folder": str(self.root / "Downloads")}, {"folder": ""}):
            self.assertEqual(resolve_download_folder(settings, self.root), (str(Path(self.downloads)), True))

    def test_default_follows_relocated_windows_downloads(self):
        self.assertEqual(resolve_download_folder({"folder": "C:/Users/user/Downloads", "folder_is_default": True}, self.root), (str(Path(self.downloads)), True))

    def test_custom_folder_is_retained(self):
        self.assertEqual(resolve_download_folder({"folder": "D:/Music"}, self.root), ("D:/Music", False))
        legacy = str(self.root / "Downloads")
        self.assertEqual(resolve_download_folder({"folder": legacy, "folder_is_default": False}, self.root), (legacy, False))

    def test_bridge_migrates_default_preserves_jobs_and_persists_explicit_choice(self):
        from PySide6.QtCore import QCoreApplication, QObject
        from yt_dw.desktop.bridge import Bridge
        app = QCoreApplication.instance() or QCoreApplication([])
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "data").mkdir()
            legacy = str(root / "Downloads")
            job = {"id": "pending", "state": "queued", "request": {"url": "https://example.com/video", "folder": legacy}}
            state = root / "data" / "settings.json"
            state.write_text(json.dumps({"folder": legacy, "jobs": [job]}), encoding="utf-8")
            parent = QObject()
            with patch("yt_dw.desktop.bridge.ROOT", root), patch("yt_dw.desktop.bridge.DATA", root / "data"):
                bridge = Bridge(parent, None)
                self.assertEqual(bridge.folder, str(Path(self.downloads)))
                self.assertEqual(bridge.queue.jobs[0]["request"]["folder"], legacy)
                bridge.save()
                self.assertTrue(json.loads(state.read_text())["folder_is_default"])
                with patch("yt_dw.desktop.bridge.QFileDialog.getExistingDirectory", return_value=legacy):
                    bridge.chooseFolder()
                bridge.timer.stop()
                self.assertFalse(json.loads(state.read_text())["folder_is_default"])
                restored = Bridge(parent, None)
                self.assertEqual(restored.folder, legacy)
                self.assertFalse(restored.folder_is_default)
                restored.timer.stop()
