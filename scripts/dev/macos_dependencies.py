"""Checksum-pinned macOS assets and safe extraction, usable on Windows."""
from pathlib import Path, PurePosixPath
import argparse
import hashlib
import json
import os
import shutil
import stat
import struct
import tarfile
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[2]
LOCK = ROOT / "vendor/macos-dependencies.json"
CACHE = ROOT / "build/macos-cache"
TOOLS = ROOT / "vendor/macos/arm64/tools"


def sha256(path):
    result = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(chunk)
    return result.hexdigest()


def download(source):
    expected = source["sha256"]
    if len(expected) != 64 or any(c not in "0123456789abcdef" for c in expected):
        raise ValueError("Missing pinned SHA256")
    CACHE.mkdir(parents=True, exist_ok=True)
    target = CACHE / source["archive"]
    if not target.is_file() or sha256(target) != expected:
        temporary = target.with_suffix(target.suffix + ".part")
        with urllib.request.urlopen(source["url"], timeout=60) as response, temporary.open("wb") as stream:
            if not response.url.startswith("https://"):
                raise ValueError("Dependency redirect must use HTTPS")
            shutil.copyfileobj(response, stream)
        if sha256(temporary) != expected:
            raise ValueError("Dependency checksum mismatch: " + source["archive"])
        temporary.replace(target)
    if sha256(target) != expected:
        raise ValueError("Dependency checksum mismatch")
    return target


def safe_member(name, root):
    if "\\" in name or ":" in name or "\x00" in name:
        raise ValueError("Unsafe archive member")
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts:
        raise ValueError("Archive path traversal")
    destination = root.joinpath(*path.parts)
    if not destination.resolve().is_relative_to(root.resolve()):
        raise ValueError("Archive escapes destination")
    return destination


def extract(archive, root):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    if zipfile.is_zipfile(archive):
        with zipfile.ZipFile(archive) as package:
            for entry in package.infolist():
                destination = safe_member(entry.filename, root)
                mode = entry.external_attr >> 16
                if stat.S_ISLNK(mode):
                    # yt-dlp ships Python framework symlinks. Only relative,
                    # confined links are accepted; preserve them on macOS.
                    link = package.read(entry).decode("utf-8")
                    if PurePosixPath(link).is_absolute() or not (destination.parent / link).resolve().is_relative_to(root.resolve()):
                        raise ValueError("Archive symlink escapes destination")
                    if os.name != "nt":
                        destination.parent.mkdir(parents=True, exist_ok=True)
                        if not destination.exists() and not destination.is_symlink():
                            destination.symlink_to(link)
                    continue
                if entry.is_dir():
                    destination.mkdir(parents=True, exist_ok=True)
                else:
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    with package.open(entry) as source, destination.open("wb") as output:
                        shutil.copyfileobj(source, output)
                    if mode:
                        destination.chmod(stat.S_IMODE(mode))
    else:
        with tarfile.open(archive) as package:
            # Source tarballs need only regular files and directories.
            for entry in package.getmembers():
                safe_member(entry.name, root)
                if not entry.isfile() and not entry.isdir():
                    raise ValueError("Source archive contains special files or links")
            package.extractall(root)


def macho_slices(path):
    data = Path(path).read_bytes()
    if data[:4] in (b"\xca\xfe\xba\xbe", b"\xca\xfe\xba\xbf"):
        count = struct.unpack_from(">I", data, 4)[0]
        fat64 = data[:4] == b"\xca\xfe\xba\xbf"
        entries = []
        for i in range(count):
            offset = 8 + i * (32 if fat64 else 20)
            cpu = struct.unpack_from(">I", data, offset)[0]
            start, size = struct.unpack_from(">QQ" if fat64 else ">II", data, offset + 8)
            entries.append((cpu, data[start:start + size]))
    elif data[:4] == b"\xcf\xfa\xed\xfe":
        entries = [(struct.unpack_from("<I", data, 4)[0], data)]
    else:
        return []
    results = []
    for cpu, image in entries:
        if len(image) < 32 or image[:4] != b"\xcf\xfa\xed\xfe":
            raise ValueError("Invalid Mach-O slice")
        commands = struct.unpack_from("<I", image, 16)[0]
        cursor, minimum = 32, None
        for _ in range(commands):
            command, size = struct.unpack_from("<II", image, cursor)
            if size < 8 or cursor + size > len(image):
                raise ValueError("Invalid Mach-O command")
            if command in (0x32, 0x24):  # LC_BUILD_VERSION / LC_VERSION_MIN_MACOSX
                version = struct.unpack_from("<I", image, cursor + (12 if command == 0x32 else 8))[0]
                minimum = (version >> 16, (version >> 8) & 255, version & 255)
            cursor += size
        results.append({"arch": {0x100000C: "arm64", 0x1000007: "x86_64"}.get(cpu, hex(cpu)), "minimum": minimum})
    return results


def require_arm64(path):
    slices = macho_slices(path)
    arm = next((item for item in slices if item["arch"] == "arm64"), None)
    if not arm or arm["minimum"] is None or tuple(arm["minimum"]) > (13, 0, 0):
        raise ValueError("Not an arm64 binary compatible with macOS 13: " + str(path))
    return slices


def prepare():
    sources = json.loads(LOCK.read_text())["sources"]
    TOOLS.mkdir(parents=True, exist_ok=True)
    extract(download(sources["yt-dlp"]), TOOLS / "yt-dlp-bundle")
    # Preserve the complete unpackaged Python dependency tree for signing.
    extract(download(sources["deno"]), TOOLS)
    notices = TOOLS / "licenses"
    notices.mkdir(exist_ok=True)
    # Same pinned Deno version as Windows; preserve its tracked MIT notice.
    shutil.copy2(ROOT / "vendor/tools/licenses/Deno-LICENSE.md", notices / "Deno-LICENSE.md")
    shutil.copy2(ROOT / "THIRD_PARTY.md", notices / "THIRD_PARTY.md")
    shutil.copy2(LOCK, notices / "source-lock.json")
    yt = TOOLS / "yt-dlp-bundle" / "yt-dlp_macos"
    report = {"yt-dlp": require_arm64(yt), "deno": require_arm64(TOOLS / "deno")}
    for name, source in sources.items():
        if name not in ("yt-dlp", "deno"):
            download(source)
    (CACHE / "verification.json").write_text(json.dumps(report, indent=2) + "\n")
    print("Archives match pinned SHA256; yt-dlp/Deno Mach-O arm64 and minimum OS checked. FFmpeg compilation pending.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["prepare"])
    parser.parse_args()
    prepare()
