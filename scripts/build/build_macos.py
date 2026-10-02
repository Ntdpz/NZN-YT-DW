"""Create the shared UI/core .app on an arm64 Mac. Signing is a separate step."""
from pathlib import Path
import os
import platform
import subprocess
import sys
import shutil
from importlib.metadata import distribution

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev"))
from macos_dependencies import TOOLS, LOCK, sha256, require_arm64
import json


def main():
    if sys.platform != "darwin" or platform.machine() != "arm64":
        raise SystemExit("Build on native Apple Silicon macOS. Intel is a later release.")
    if os.environ.get("QTWEBENGINE_DISABLE_SANDBOX") or "--no-sandbox" in os.environ.get("QTWEBENGINE_CHROMIUM_FLAGS", ""):
        raise SystemExit("Do not disable Chromium sandbox for builds or tests.")
    report = json.loads((TOOLS / "build-receipt.json").read_text())
    if report["source_lock_sha256"] != sha256(LOCK):
        raise SystemExit("FFmpeg build receipt uses a stale source lock")
    for name in ("ffmpeg", "ffprobe"):
        if sha256(TOOLS / name) != report["files"][name]["sha256"]:
            raise SystemExit("FFmpeg checksum mismatch")
        require_arm64(TOOLS / name)
    require_arm64(TOOLS / "deno")
    require_arm64(TOOLS / "yt-dlp-bundle/yt-dlp_macos")
    for name in ("PySide6", "PySide6_Addons", "PySide6_Essentials", "shiboken6"):
        package = distribution(name)
        copied = False
        for file in package.files or []:
            if "licenses" in file.parts and package.locate_file(file).is_file():
                target = TOOLS / "licenses" / name / Path(*file.parts[file.parts.index("licenses") + 1:])
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(package.locate_file(file), target)
                copied = True
        if not copied:
            raise RuntimeError("Missing Qt/Shiboken license files: " + name)
    from PySide6.QtCore import QRectF
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer
    iconset = ROOT / "build/macos-icon.iconset"
    iconset.mkdir(parents=True, exist_ok=True)
    renderer = QSvgRenderer(str(ROOT / "assets/ui/icon.svg"))
    for size in (16, 32, 128, 256, 512):
        for scale in (1, 2):
            pixels = size * scale
            image = QImage(pixels, pixels, QImage.Format.Format_ARGB32)
            image.fill(0)
            painter = QPainter(image)
            renderer.render(painter, QRectF(0, 0, pixels, pixels))
            painter.end()
            image.save(str(iconset / f"icon_{size}x{size}{'@2x' if scale == 2 else ''}.png"))
    subprocess.run(["/usr/bin/iconutil", "-c", "icns", str(iconset), "-o", str(ROOT / "build/macos-icon.icns")], check=True)
    env = os.environ.copy()
    env["MACOSX_DEPLOYMENT_TARGET"] = "13.0"
    env.pop("YT_DW_ONEFILE", None)
    env.pop("DYLD_LIBRARY_PATH", None)
    env.pop("DYLD_FRAMEWORK_PATH", None)
    subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--distpath", str(ROOT / "dist/macos"),
                    "--workpath", str(ROOT / "build/pyinstaller-macos"), str(ROOT / "scripts/build/application.spec")], cwd=ROOT, env=env, check=True)


if __name__ == "__main__":
    main()
