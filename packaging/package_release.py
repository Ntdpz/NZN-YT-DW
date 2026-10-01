"""Build a clean portable ZIP and checksum all three Windows distributables."""
from pathlib import Path
import hashlib
import json
import zipfile
import sys

root = Path(__file__).resolve().parents[1]
portable = root / "dist" / "YT-DW"
output = (root / sys.argv[1]).resolve() if len(sys.argv) > 1 else root / "dist" / "release"
output.mkdir(parents=True, exist_ok=True)
archive = output / "YT-DW-Windows-x64.zip"
files = []
for name in ("_internal", "tools"):
    files += [(path, "YT-DW/" + path.relative_to(portable).as_posix()) for path in (portable / name).rglob("*") if path.is_file()]
files += [(portable / "YT-DW.exe", "YT-DW/YT-DW.exe")]
files += [(root / name, "YT-DW/" + name) for name in ("README.md", "THIRD_PARTY.md", "TEST_RESULTS.md")]
files += [(path, "YT-DW/" + path.relative_to(root).as_posix()) for path in (root / "docs").rglob("*") if path.is_file()]
with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as package:
    for number, (path, name) in enumerate(sorted(files, key=lambda entry: entry[1])):
        package.write(path, name)
        if number % 250 == 0:
            print(f"ZIP: {number}/{len(files)} files", flush=True)
with zipfile.ZipFile(archive) as package:
    assert package.testzip() is None, "ZIP CRC verification failed"
    names = set(package.namelist())
    assert not any(name.startswith(("YT-DW/data/", "YT-DW/Downloads/")) for name in names)
    for required in ("YT-DW/YT-DW.exe", "YT-DW/_internal/ui/player.html", "YT-DW/tools/yt-dlp.exe", "YT-DW/tools/ffmpeg.exe", "YT-DW/tools/ffprobe.exe", "YT-DW/tools/deno.exe", "YT-DW/THIRD_PARTY.md"):
        assert required in names, required

def digest(path):
    hasher = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.hexdigest()

assets = [output / name for name in ("YT-DW-Single-x64.exe", "YT-DW-Windows-x64.zip", "YT-DW-Setup-x64.exe")]
checksums = [(digest(path), path.name) for path in assets]
(output / "SHA256SUMS.txt").write_text("".join(f"{checksum}  {name}\n" for checksum, name in checksums), encoding="ascii")
print(json.dumps({"assets": [{"name": path.name, "bytes": path.stat().st_size, "sha256": checksum} for path, (checksum, _) in zip(assets, checksums)], "private_data_included": False}), flush=True)
