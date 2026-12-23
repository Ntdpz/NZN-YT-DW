"""Release selection, bounded staging and portable file replacement."""
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import shutil
import stat
import time
import zipfile

from yt_dw.services.updater import RELEASES, release_fetcher, verify_payload

LATEST = "https://api.github.com/repos/Ntdpz/NZN-YT-DW/releases/latest"
ASSETS = {"installer": "YT-DW-Setup-x64.exe", "portable": "YT-DW-Windows-x64.zip",
          "single": "YT-DW-Single-x64.exe"}
CHECKSUMS = "SHA256SUMS.txt"
STAGE = ".yt-dw-update"
HELPER = "YT-DW-Updater.exe"
APP_EXE = "YT-DW.exe"
MANAGED = (APP_EXE, "_internal", "tools")
LIMIT = 1024 ** 3
TOKEN = re.compile(r"[a-f0-9]{32}")
UNINSTALL = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\{8E82FAF1-557E-4875-9853-47B7C33F120B}_is1"


@dataclass(frozen=True)
class Release:
    version: str
    asset: str
    url: str
    size: int
    sha256: str


def version_tuple(value):
    if not isinstance(value, str) or not re.fullmatch(r"(?:0|[1-9][0-9]{0,4})(?:\.(?:0|[1-9][0-9]{0,4})){2}", value):
        raise ValueError("รูปแบบเวอร์ชันอัปเดตไม่ถูกต้อง")
    return tuple(map(int, value.split(".")))


def release_for(current, mode, fetch):
    metadata = json.loads(fetch(LATEST, 1024 ** 2, accept="application/vnd.github+json"))
    if not isinstance(metadata, dict) or metadata.get("draft") is not False or metadata.get("prerelease") is not False:
        raise ValueError("ข้อมูล GitHub Release ไม่ถูกต้อง")
    tag = metadata.get("tag_name")
    if not isinstance(tag, str) or not tag.startswith("v"):
        raise ValueError("ไม่พบแท็กรุ่นอัปเดต")
    version = tag[1:]
    if version_tuple(version) <= version_tuple(current):
        return None

    def selected(name, maximum):
        matches = [item for item in metadata["assets"] if item["name"] == name]
        url = f"{RELEASES}/download/{tag}/{name}"
        if len(matches) != 1:
            raise ValueError(f"ไม่พบไฟล์ {name} สำหรับรุ่นนี้")
        asset = matches[0]
        if (asset.get("browser_download_url") != url or asset.get("state") != "uploaded"
                or type(asset.get("size")) is not int or not 0 < asset["size"] <= maximum):
            raise ValueError(f"ข้อมูลไฟล์ {name} ไม่ถูกต้อง")
        return asset, url

    name = ASSETS[mode]
    asset, url = selected(name, LIMIT)
    _, sums_url = selected(CHECKSUMS, 64 * 1024)
    sums = fetch(sums_url, 64 * 1024).decode("ascii")
    hashes = [parts[0].lower() for line in sums.splitlines()
              if len(parts := line.split()) == 2 and parts[1].lstrip("*") == name]
    if len(hashes) != 1 or not re.fullmatch(r"[a-f0-9]{64}", hashes[0]):
        raise ValueError(f"ไม่พบ SHA-256 ที่ตรวจสอบได้สำหรับ {name}")
    if asset.get("digest") and asset["digest"] != "sha256:" + hashes[0]:
        raise ValueError("ข้อมูล SHA-256 ของ GitHub และไฟล์ตรวจสอบไม่ตรงกัน")
    return Release(version, name, url, asset["size"], hashes[0])


def install_mode(executable, resource):
    import winreg

    root = executable.parent
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, UNINSTALL, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as key:
            installed = Path(winreg.QueryValueEx(key, "InstallLocation")[0]).resolve()
    except FileNotFoundError:
        installed = None
    if resource.parent == root and resource.name == "_internal":
        if installed == root and executable.name.casefold() == APP_EXE.casefold():
            return "installer"
        # A moved installation must not receive the portable ZIP.
        if any(root.glob("unins*.exe")) or executable.name.casefold() != APP_EXE.casefold():
            raise ValueError("ระบุรูปแบบการติดตั้งไม่ได้")
        return "portable"
    if resource.name.startswith("_MEI") and installed != root:
        return "single"
    raise ValueError("ระบุรูปแบบการติดตั้งไม่ได้")


def cleanup_finished(stage):
    # The helper can still be exiting. Only delete the stage once its EXE unlocks.
    if (stage / "finished").is_file() and not is_link(stage):
        try:
            (stage / HELPER).unlink(missing_ok=True)
            shutil.rmtree(stage)
        except OSError:
            pass


def is_link(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    return stat.S_ISLNK(info.st_mode) or bool(getattr(info, "st_file_attributes", 0) & 0x400)


def stage_release(executable, helper, release, progress):
    stage = executable.parent / STAGE
    cleanup_finished(stage)
    try:
        stage.mkdir()
    except FileExistsError as exc:
        raise ValueError(f"มีอัปเดตค้างอยู่ โปรดตรวจสอบโฟลเดอร์ {stage}") from exc
    try:
        payload = stage / release.asset
        last = -1

        def report(size):
            nonlocal last
            percent = size * 100 // release.size
            if percent != last:
                progress(percent)
                last = percent

        with release_fetcher() as fetch, payload.open("xb") as stream:
            size = fetch(release.url, release.size, stream, progress=report)
        if size != release.size:
            raise ValueError("ดาวน์โหลดไฟล์อัปเดตไม่ครบ")
        verify_payload(payload, release.sha256)
        shutil.copyfile(helper, stage / HELPER)
        return stage
    except Exception:
        shutil.rmtree(stage, ignore_errors=True)
        raise


def unpack_portable(payload, destination):
    required = {APP_EXE, f"_internal/{HELPER}", "_internal/ui/index.html", "_internal/ui/player.html",
                "tools/yt-dlp.exe", "tools/ffmpeg.exe", "tools/ffprobe.exe", "tools/deno.exe"}
    with zipfile.ZipFile(payload) as archive:
        entries = archive.infolist()
        if len(entries) > 16000 or sum(entry.file_size for entry in entries) > 3 * LIMIT:
            raise ValueError("Portable ZIP ใหญ่เกินขอบเขต")
        files = {}
        seen = set()
        for entry in entries:
            parts = entry.filename.removesuffix("/").split("/")
            if (parts[0] != "YT-DW" or any(not re.fullmatch(r"[A-Za-z0-9_+. -]+", part)
                    or part.endswith((".", " ")) or re.match(r"(?i)^(CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9])(?:\.|$)", part)
                    for part in parts) or stat.S_IFMT(entry.external_attr >> 16) not in (0, stat.S_IFREG, stat.S_IFDIR)
                    or entry.external_attr & 0x400):
                raise ValueError("พบเส้นทางที่ไม่ปลอดภัยใน Portable ZIP")
            name = "/".join(parts[1:])
            if name.casefold() in seen:
                raise ValueError("พบชื่อไฟล์ซ้ำใน Portable ZIP")
            seen.add(name.casefold())
            if entry.is_dir():
                continue
            if len(parts) == 2 and name in ("README.md", "THIRD_PARTY.md") or len(parts) == 3 and parts[1] == "docs" and name.endswith(".md"):
                continue  # Local documentation and any custom files stay in place.
            if not (name == APP_EXE or len(parts) > 2 and parts[1] in MANAGED[1:]):
                raise ValueError("พบไฟล์นอกขอบเขตอัปเดต Portable")
            files[name] = entry
        if not required.issubset(files):
            raise ValueError("Portable ZIP มีไฟล์แอปหรือเครื่องมือไม่ครบ")
        for name, entry in files.items():
            path = destination / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(entry) as source, path.open("xb") as target:
                shutil.copyfileobj(source, target, 1024 * 1024)


class RecoveryRequired(RuntimeError):
    pass


def move(source, destination):
    for attempt in range(20):
        try:
            source.rename(destination)
            return
        except PermissionError:
            if attempt == 19:
                raise
            time.sleep(0.25)  # WebEngine or the one-file bootloader may still be exiting.


def replace_portable(root, prepared, names, token, launch):
    # Swap the executable out first and publish it last. Keep original files near the app.
    backup = root / (".yt-dw-backup-" + token)
    backup.mkdir()
    removed, installed = [], []
    try:
        for name in names:
            target = root / name
            if is_link(target) or not target.exists():
                raise ValueError(f"ไม่สามารถแทนที่ {target}")
            move(target, backup / name)
            removed.append(name)
        for name in reversed(names):
            move(prepared / name, root / name)
            installed.append(name)
        launch()
    except Exception:
        try:
            for name in reversed(installed):
                move(root / name, prepared / name)
            for name in reversed(removed):
                move(backup / name, root / name)
            backup.rmdir()
        except OSError as exc:
            raise RecoveryRequired(f"กู้คืนอัตโนมัติไม่ได้ ไฟล์เดิมอยู่ที่ {backup}\n{exc}") from exc
        raise
    return backup
