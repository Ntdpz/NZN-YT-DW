import hashlib
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from yt_dw import __version__
from yt_dw.services.app_update import ASSETS, CHECKSUMS, LATEST, MANAGED, release_for, replace_portable, unpack_portable
from yt_dw.services.updater import RELEASES, verify_payload


class AppUpdateTests(unittest.TestCase):
    def test_version_sources_agree(self):
        version = re.escape(__version__)
        for name, pattern in {
            "pyproject.toml": rf'version = "{version}"',
            "scripts/build/installer.iss": rf'AppVersion "{version}"',
            "scripts/build/application.spec": rf"CFBundleShortVersionString': '{version}', 'CFBundleVersion': '{version}'",
            "scripts/build/version-info.txt": rf"StringStruct\('(?:FileVersion|ProductVersion)', '{version}'\)",
        }.items():
            self.assertRegex((ROOT / name).read_text(encoding="utf-8"), pattern, name)
        pe = (ROOT / "scripts/build/version-info.txt").read_text(encoding="utf-8")
        version_fields = re.findall(r"(?:filevers|prodvers)=\(([^)]+)\)", pe)
        self.assertEqual(version_fields, [__version__.replace(".", ", ") + ", 0"] * 2)
        self.assertEqual(re.findall(r"StringStruct\('(?:FileVersion|ProductVersion)', '([^']+)'\)", pe), [__version__] * 2)

    def setUp(self):
        self.checksum = hashlib.sha256(b"fixture").hexdigest()
        self.tag = "v3.10.0"
        self.metadata = {"tag_name": self.tag, "draft": False, "prerelease": False, "assets": [
            {"name": name, "state": "uploaded", "size": 128, "digest": "sha256:" + self.checksum,
             "browser_download_url": f"{RELEASES}/download/{self.tag}/{name}"}
            for name in [*ASSETS.values(), CHECKSUMS]
        ]}
        self.sums = "".join(f"{self.checksum}  {name}\n" for name in ASSETS.values()).encode("ascii")

    def fetch(self, url, limit, **kwargs):
        if url == LATEST:
            return json.dumps(self.metadata).encode()
        self.assertEqual(url, f"{RELEASES}/download/{self.tag}/{CHECKSUMS}")
        return self.sums

    def test_select_by_install_form_and_compare_numeric_versions(self):
        for mode, name in ASSETS.items():
            with self.subTest(mode=mode):
                release = release_for("3.9.7", mode, self.fetch)
                self.assertEqual((release.asset, release.version, release.sha256), (name, "3.10.0", self.checksum))
        self.assertIsNone(release_for("3.10.0", "portable", self.fetch))
        self.assertIsNone(release_for("4.0.0", "installer", self.fetch))

    def test_wrong_release_origin_or_checksum_is_rejected(self):
        asset = self.metadata["assets"][0]
        expected = asset["browser_download_url"]
        asset["browser_download_url"] = "https://github.com/another/project/releases/download/asset"
        with self.assertRaises(ValueError):
            release_for("3.0.0", "installer", self.fetch)
        asset["browser_download_url"] = expected
        with patch.object(self, "sums", b"0" * 64 + b"  YT-DW-Setup-x64.exe"):
            with self.assertRaises(ValueError):
                release_for("3.0.0", "installer", self.fetch)
        self.metadata["draft"] = True
        with self.assertRaises(ValueError):
            release_for("3.0.0", "installer", self.fetch)

    def test_invalid_payload_and_unsafe_archives_are_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            payload = root / "candidate.zip"
            for name in ("YT-DW/tools/../../outside", "YT-DW/tools/file:ads", "YT-DW/data/settings.json", "YT-DW/tools/CON.txt"):
                with self.subTest(name=name):
                    with zipfile.ZipFile(payload, "w") as archive:
                        archive.writestr(name, b"unexpected")
                    with self.assertRaises(ValueError):
                        unpack_portable(payload, root / "prepared")
            with self.assertRaises(ValueError):
                verify_payload(payload, self.checksum)
            self.assertFalse((root / "prepared").exists())

    def test_portable_launch_failure_restores_app_and_preserves_user_files(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            prepared = root / "prepared"
            prepared.mkdir()
            for folder, content in ((root, "old"), (prepared, "new")):
                (folder / MANAGED[0]).write_text(content)
                for name in MANAGED[1:]:
                    (folder / name).mkdir()
                    (folder / name / "version").write_text(content)
            user = root / "data"
            user.mkdir()
            (user / "settings.json").write_text("paused queue")

            def fail():
                self.assertEqual((root / MANAGED[0]).read_text(), "new")
                raise RuntimeError("app failed to start")

            with self.assertRaisesRegex(RuntimeError, "failed to start"):
                replace_portable(root, prepared, MANAGED, "test", fail)
            self.assertEqual((root / MANAGED[0]).read_text(), "old")
            for name in MANAGED[1:]:
                self.assertEqual((root / name / "version").read_text(), "old")
            self.assertEqual((user / "settings.json").read_text(), "paused queue")
            self.assertFalse(list(root.glob(".yt-dw-backup-*")))
