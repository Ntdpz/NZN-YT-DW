import io
from pathlib import Path
import struct
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev"))
from macos_dependencies import extract, require_arm64, safe_member


class MacBuildTests(unittest.TestCase):
    def test_archive_traversal_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name in ("../secret", "/absolute", "C:/secret", "a\\..\\secret"):
                with self.assertRaises(ValueError):
                    safe_member(name, root)
            archive = root / "probe.zip"
            with zipfile.ZipFile(archive, "w") as z:
                z.writestr("../secret", "payload")
            with self.assertRaises(ValueError):
                extract(archive, root / "extract")
            self.assertFalse((root / "secret").exists())

    def test_arm64_minimum_os_enforced(self):
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "binary"
            for cpu, minimum, valid in ((0x100000C, 13 << 16, True), (0x100000C, 14 << 16, False), (0x1000007, 13 << 16, False)):
                header = struct.pack("<IIIIIIII", 0xFEEDFACF, cpu, 0, 2, 1, 24, 0, 0)
                file.write_bytes(header + struct.pack("<IIIIII", 0x32, 24, 1, minimum, minimum, 0))
                if valid:
                    self.assertEqual(require_arm64(file)[0]["arch"], "arm64")
                else:
                    with self.assertRaises(ValueError):
                        require_arm64(file)
