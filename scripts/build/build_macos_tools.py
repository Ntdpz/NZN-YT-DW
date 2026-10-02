"""Build FFmpeg/ffprobe from pinned sources on Apple Silicon, retaining codecs."""
from pathlib import Path
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "dev"))
from macos_dependencies import ROOT, LOCK, TOOLS, download, extract, prepare, require_arm64, sha256


def build():
    if sys.platform != "darwin" or platform.machine() != "arm64":
        raise SystemExit("Requires a native Apple Silicon Mac; no Windows cross-build claim.")
    for executable in ("clang", "make", "pkg-config"):
        if not shutil.which(executable):
            raise SystemExit("Build-machine prerequisite missing: " + executable)
    prepare()
    sources = json.loads(LOCK.read_text())["sources"]
    workspace = ROOT / "build/macos-toolchain"
    workspace.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="arm64-", dir=workspace))
    prefix = work / "prefix"
    prefix.mkdir()
    env = os.environ.copy()
    env.update(MACOSX_DEPLOYMENT_TARGET="13.0", CC="clang", CXX="clang++",
               CFLAGS="-arch arm64 -mmacosx-version-min=13.0 -O2",
               CXXFLAGS="-arch arm64 -mmacosx-version-min=13.0 -O2",
               LDFLAGS="-arch arm64 -mmacosx-version-min=13.0",
               PKG_CONFIG_PATH=str(prefix / "lib/pkgconfig"),
               PKG_CONFIG_LIBDIR=str(prefix / "lib/pkgconfig"))
    jobs = str(os.cpu_count() or 2)

    def run(args, cwd):
        subprocess.run(args, cwd=cwd, env=env, check=True)

    for name in ("ogg", "vorbis", "opus", "lame", "x264", "libvpx", "ffmpeg"):
        destination = work / name
        extract(download(sources[name]), destination)
        directories = [p for p in destination.iterdir() if p.is_dir()]
        if len(directories) != 1:
            raise RuntimeError("Unexpected source tree: " + name)
        source = directories[0]
        common = ["./configure", "--prefix=" + str(prefix)]
        if name == "x264":
            options = ["--enable-static", "--disable-cli", "--host=aarch64-apple-darwin", "--extra-cflags=" + env["CFLAGS"], "--extra-ldflags=" + env["LDFLAGS"]]
        elif name == "libvpx":
            options = ["--target=arm64-darwin20-gcc", "--disable-shared", "--enable-static", "--disable-examples", "--disable-unit-tests"]
        elif name == "ffmpeg":
            options = ["--arch=arm64", "--target-os=darwin", "--cc=clang", "--enable-static", "--disable-shared",
                       "--enable-gpl", "--enable-version3", "--enable-securetransport", "--enable-libx264",
                       "--enable-libvpx", "--enable-libmp3lame", "--enable-libopus", "--enable-libvorbis",
                       "--pkg-config-flags=--static", "--extra-cflags=" + env["CFLAGS"], "--extra-ldflags=" + env["LDFLAGS"]]
        else:
            options = ["--disable-shared", "--enable-static", "--host=aarch64-apple-darwin"]
            if name == "lame":
                options += ["--disable-frontend"]
        run(common + options, source)
        run(["make", "-j", jobs], source)
        run(["make", "install"], source)
        notices = TOOLS / "licenses" / name
        notices.mkdir(parents=True, exist_ok=True)
        for file in source.iterdir():
            if file.is_file() and file.name.startswith(("COPYING", "LICENSE", "AUTHORS")):
                shutil.copy2(file, notices / file.name)

    report = {"source_lock_sha256": sha256(LOCK), "target": "arm64", "minimum_macos": "13.0", "workspace": str(work), "files": {}}
    for name in ("ffmpeg", "ffprobe"):
        target = TOOLS / name
        shutil.copy2(prefix / "bin" / name, target)
        require_arm64(target)
        links = subprocess.check_output(["/usr/bin/otool", "-L", str(target)], text=True)
        for line in links.splitlines()[1:]:
            library = line.strip().split(" (", 1)[0]
            if not library.startswith(("/usr/lib/", "/System/Library/")):
                raise RuntimeError("Non-system dynamic dependency: " + library)
        version = subprocess.check_output([str(target), "-version"], text=True).splitlines()[0]
        report["files"][name] = {"sha256": sha256(target), "version": version, "otool": links}
    encoders = subprocess.check_output([str(TOOLS / "ffmpeg"), "-encoders"], text=True, stderr=subprocess.STDOUT)
    for codec in ("libx264", "libvpx-vp9", "libmp3lame", "aac", "alac", "flac", "libopus", "libvorbis", "pcm_s16le", "mjpeg"):
        if codec not in encoders:
            raise RuntimeError("Required codec missing: " + codec)
    shutil.copy2(LOCK, TOOLS / "licenses/source-lock.json")
    (TOOLS / "build-receipt.json").write_text(json.dumps(report, indent=2) + "\n")
    print("Built verified arm64 FFmpeg/ffprobe. Work and source archives retained for audit/source distribution.")


if __name__ == "__main__":
    build()
