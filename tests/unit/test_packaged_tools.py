import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "src"))
import yt_dw.services.downloader as downloader


class PackagedToolTests(unittest.TestCase):
    @unittest.skipUnless(sys.platform == "win32", "Windows one-file update layout; Mac uses immutable bundles")
    def test_onefile_resources_and_persistent_update(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "app"
            resource = Path(directory) / "extracted"
            (resource / "tools").mkdir(parents=True)
            bundled = resource / "tools" / "yt-dlp.exe"
            bundled.write_bytes(b"bundled tool")
            with patch.object(downloader, "ROOT", root), patch.object(downloader, "RESOURCE", resource):
                self.assertEqual(downloader.find_tool("yt-dlp"), str(bundled))
                updated = Path(downloader.updatable_tool("yt-dlp"))
                self.assertEqual(updated, root / "tools" / "yt-dlp.exe")
                self.assertEqual(updated.read_bytes(), b"bundled tool")
                updated.write_bytes(b"persistent update")
                self.assertEqual(downloader.find_tool("yt-dlp"), str(updated))
                self.assertEqual(Path(downloader.updatable_tool("yt-dlp")).read_bytes(), b"persistent update")
