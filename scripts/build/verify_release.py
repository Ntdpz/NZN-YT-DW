"""Verify distributables in fresh folders, without developer tools on PATH."""
from pathlib import Path
import functools
import hashlib
import http.server
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import uuid
import winreg
import zipfile
from PySide6.QtCore import QStandardPaths

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root))
sys.path.insert(0, str(root / "tests/integration"))
from app_update_portable import exercise

release = (root / sys.argv[1]).resolve() if len(sys.argv) > 1 else root / "dist" / "release"
# Python 3.10 has no tomllib; the project version is a single `version = "x.y.z"` line.
version = re.search(r'^version = "([^"]+)"', (root / "pyproject.toml").read_text(encoding="utf-8"), re.M).group(1)
work = root / "build" / ("release-verify-" + uuid.uuid4().hex[:8])
work.mkdir(parents=True)
flags = subprocess.CREATE_NO_WINDOW
environment = os.environ.copy()
environment["PATH"] = str(Path(os.environ["WINDIR"]) / "System32") + ";" + os.environ["WINDIR"]
for variable in ("PYTHONPATH", "PYTHONHOME", "QT_PLUGIN_PATH", "QML2_IMPORT_PATH"):
    environment.pop(variable, None)

def run(args, timeout=180):
    return subprocess.run([str(arg) for arg in args], cwd=work, env=environment, creationflags=flags, timeout=timeout, check=True)

def smoke(executable, name):
    report = work / (name + ".json")
    started = time.monotonic()
    # Production blocks private network URLs; network/download fixtures are
    # exercised through source tests with explicit injected test policy.
    run([executable, "--smoke-test", report, "--smoke-local-media", sample])
    result = json.loads(report.read_text(encoding="utf-8"))
    assert result["connected"] and result["ready"], result
    assert result["version"] == "v" + version and result["update_helper"], result
    assert result["update_mode"] == ("portable" if name == "zip" else name), result
    assert result["tools"] == "เครื่องมือพร้อมใช้งาน", result
    assert all(check["exit_code"] == 0 for check in result["tool_checks"].values()), result
    assert Path(result["data_root"]) == executable.parent, result
    assert Path(result["download_folder"]) == Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DownloadLocation)), result
    info = result["download_check"]
    assert 1.8 < float(info["format"]["duration"]) < 2.3 and info["streams"][0]["codec_name"] == "mp3", result
    print(json.dumps({"form": name, "launch_seconds": round(time.monotonic() - started, 2), "tools": result["tool_checks"]}), flush=True)
    return result

if "--portable-only" in sys.argv:
    portable = work / "แบบพกพา" / "YT-DW"
    portable.mkdir(parents=True)
    for name in ("YT-DW.exe", "_internal", "tools"):
        source = release / name
        if source.is_dir():
            shutil.copytree(source, portable / name)
        else:
            shutil.copy2(source, portable / name)
    sample = work / "sample.mp4"
    run([portable / "tools/ffmpeg.exe", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=320x180:rate=24", "-f", "lavfi", "-i", "sine=frequency=440", "-t", "5", "-c:v", "libx264", "-c:a", "aac", sample])
    result = smoke(portable / "YT-DW.exe", "portable")
    (work / "result.json").write_text(json.dumps({"scope": "portable-only", "clean_path": True, "result": result}, ensure_ascii=False, indent=2), encoding="utf-8")
    print("PASS: isolated portable launch, bundled tools, local MP3 cut; ZIP/single/installer are not checked in this mode.")
    sys.exit(0)

checksums = [line.split("  ", 1) for line in (release / "SHA256SUMS.txt").read_text(encoding="ascii").splitlines()]
names = [name for _, name in checksums]
expected_names = {"YT-DW-Windows-x64.zip", "YT-DW-Single-x64.exe", "YT-DW-Setup-x64.exe"}
assert len(set(names)) == len(names) and set(names) <= expected_names, names
assert set(names) == expected_names or "--zip-only" in sys.argv and "YT-DW-Windows-x64.zip" in names, names
zip_checksum_verified = False
for expected, name in checksums:
    if "--zip-only" in sys.argv and name != "YT-DW-Windows-x64.zip":
        continue
    hasher = hashlib.sha256()
    with (release / name).open("rb") as stream:
        for chunk in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            hasher.update(chunk)
    assert hasher.hexdigest() == expected, name
    if name == "YT-DW-Windows-x64.zip":
        zip_checksum_verified = True
print("PASS: all release checksums", flush=True)

with zipfile.ZipFile(release / "YT-DW-Windows-x64.zip") as archive:
    assert not any(name.startswith(("YT-DW/data/", "YT-DW/Downloads/")) for name in archive.namelist())
    archive.extractall(work / "ZIP แบบพกพา")
portable = work / "ZIP แบบพกพา" / "YT-DW"
media = work / "media"
media.mkdir()
sample = media / "sample.mp4"
run([portable / "tools" / "ffmpeg.exe", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "testsrc2=size=320x180:rate=25", "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=44100", "-t", "5", "-c:v", "libx264", "-c:a", "aac", "-movflags", "+faststart", sample])
zip_result = smoke(portable / "YT-DW.exe", "zip")
if "--zip-only" in sys.argv:
    assert zip_checksum_verified, "Portable ZIP checksum missing"
    (work / "result.json").write_text(json.dumps({"scope": "zip-only", "clean_path": True, "result": zip_result}, ensure_ascii=False, indent=2), encoding="utf-8")
    print("PASS: portable ZIP checksum, extracted launch, bundled tools and local MP3 cut.")
    sys.exit(0)
single_folder = work / "ไฟล์เดียว"
single_folder.mkdir()
single = single_folder / "YT-DW-Single-x64.exe"
shutil.copy2(release / single.name, single)
assert list(single_folder.iterdir()) == [single]
single_result = smoke(single, "single")
assert single_result["data_root"] != single_result["resource_root"], single_result
assert not Path(single_result["resource_root"]).exists(), "One-file extraction was not cleaned up"
sums = {name: checksum for checksum, name in checksums}
single_backup = exercise(single_folder, release / single.name, sums[single.name], success=True, mode="single",
                         executable_name=single.name, bundled_helper=portable / "_internal" / "YT-DW-Updater.exe")
assert (single_backup / single.name).is_file(), single_backup

# Keep the real user's existing installation intact if this test is reused later.
registry_path = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\{8E82FAF1-557E-4875-9853-47B7C33F120B}_is1"
try:
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, registry_path):
        raise RuntimeError("Existing YT-DW installation: do not replace it during verification")
except FileNotFoundError:
    pass
installed = work / "ติดตั้งทดสอบ"
shortcut = Path(os.environ["APPDATA"]) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "YT-DW" / "YT-DW.lnk"
assert not shortcut.exists(), "Do not replace an existing YT-DW shortcut during verification"
run([release / "YT-DW-Setup-x64.exe", "/VERYSILENT", "/SUPPRESSMSGBOXES", "/SP-", "/NORESTART", "/LANG=thai", "/DIR=" + str(installed), "/TASKS=", "/LOG=" + str(work / "installer.log")], 300)
with winreg.OpenKey(winreg.HKEY_CURRENT_USER, registry_path) as entry:
    assert winreg.QueryValueEx(entry, "DisplayName")[0].startswith("YT-DW")
    assert winreg.QueryValueEx(entry, "DisplayVersion")[0] == version, version
    assert Path(winreg.QueryValueEx(entry, "InstallLocation")[0]).resolve() == installed.resolve()
assert shortcut.is_file(), "Start Menu shortcut missing"
assert not (installed / "Downloads").exists(), "Installer contains downloaded user files"
installer_result = smoke(installed / "YT-DW.exe", "installer")
user_downloads = installed / "Downloads"
user_downloads.mkdir()
output = user_downloads / "verification-user-file.mp3"
shutil.copy2(installer_result["local_media_output"], output)
probe = subprocess.check_output([str(installed / "tools" / "ffprobe.exe"), "-v", "error", "-show_entries", "format=duration:stream=codec_name", "-of", "json", str(output)], creationflags=flags)
info = json.loads(probe)
assert 1.8 < float(info["format"]["duration"]) < 2.3 and info["streams"][0]["codec_name"] == "mp3", info
print("PASS: all three apps converted the local 1–3 second MP3 cut; network downloads are tested separately", flush=True)

state = installed / "data" / "settings.json"
state.parent.mkdir(exist_ok=True)
state.write_text('{"verification":true}', encoding="utf-8")
preserved = {path: path.read_bytes() for path in (state, output)}
setup = "YT-DW-Setup-x64.exe"
exercise(installed, release / setup, sums[setup], success=True, mode="installer")
assert all(path.exists() for path in preserved), "Update removed user files"
assert json.loads(state.read_text(encoding="utf-8"))["verification"] is True
assert output.read_bytes() == preserved[output]
preserved[state] = state.read_bytes()  # The relaunched app saves its settings on close.
run([installed / "unins000.exe", "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"], 180)
assert not (installed / "YT-DW.exe").exists() and not shortcut.exists()
assert all(path.read_bytes() == content for path, content in preserved.items()), "Uninstaller removed user data"
try:
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, registry_path):
        raise AssertionError("Uninstall entry remains")
except FileNotFoundError:
    pass
summary = {"checksums": True, "zip_launch": True, "single_launch": True, "single_update": True, "installer_launch": True, "installer_update": True, "start_menu_shortcut": True, "mp3_cut": info, "uninstall": True, "user_files_preserved": True, "clean_path": True, "test_directory": str(work)}
(work / "result.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(summary, ensure_ascii=False), flush=True)
