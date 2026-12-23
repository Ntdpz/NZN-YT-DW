"""Exercise the bundled updater with a verified release ZIP and a broken launch fixture."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import uuid
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from yt_dw import __version__
from yt_dw.services.app_update import APP_EXE, ASSETS, HELPER, STAGE, cleanup_finished


def wait_until(condition, timeout=120):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if result := condition():
            return result
        time.sleep(0.25)
    raise TimeoutError("Timed out waiting for " + condition.__name__)


def close_app(executable):
    # Resolve by full path so a personal YT-DW or a concurrent test is never closed.
    command = r"""Get-Process -ErrorAction SilentlyContinue | Where-Object {
        $_.MainWindowHandle -ne 0 -and $_.Path -eq $env:YT_DW_TEST_CLOSE_PATH
    } | ForEach-Object { if ($_.CloseMainWindow()) { $_.WaitForExit(10000) } }"""
    result = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
                            env={**os.environ, "YT_DW_TEST_CLOSE_PATH": str(executable)},
                            stdout=subprocess.PIPE, text=True, check=True)
    return "True" in result.stdout


def exercise(root, payload, sha256, success, *, mode="portable", executable_name=APP_EXE, bundled_helper=None):
    stage = root / STAGE
    stage.mkdir()
    token = uuid.uuid4().hex
    (stage / "handoff").write_text(token, encoding="ascii")
    shutil.copyfile(payload, stage / ASSETS[mode])
    helper = stage / HELPER
    shutil.copyfile(bundled_helper or root / "_internal" / HELPER, helper)
    # Hold a test process open until the helper acknowledges the Windows exit handoff.
    prior = subprocess.Popen([sys.executable, "-c", "input()"], stdin=subprocess.PIPE)
    process = subprocess.Popen([str(helper), mode, executable_name, str(prior.pid), token, __version__, sha256],
                               cwd=stage, env={**os.environ, "QTWEBENGINE_CHROMIUM_FLAGS": "--disable-gpu"})
    try:
        wait_until(lambda: (stage / "helper-ready").is_file(), timeout=30)
        assert not (stage / "prepared").exists()
        prior.communicate(input=b"\n", timeout=20)
        if success:
            wait_until(lambda: (stage / (token + ".ready")).is_file() or not stage.exists())
        else:
            wait_until(lambda: (stage / "finished").is_file() or not stage.exists())
            wait_until(lambda: close_app(helper), timeout=30)
        assert process.wait(timeout=30) == 0
        wait_until(lambda: close_app(root / executable_name), timeout=45)
    finally:
        if prior.poll() is None:
            prior.terminate()
        if process.poll() is None:
            process.terminate()
        close_app(root / executable_name)
    cleanup_finished(stage)
    return root / (".yt-dw-backup-" + token)


def main():
    release = (ROOT / (sys.argv[1] if len(sys.argv) > 1 else "dist/release")).resolve()
    work = ROOT / "build" / ("app-update-portable-" + uuid.uuid4().hex[:8])
    work.mkdir()
    payload = release / ASSETS["portable"]
    checksums = {name: digest for digest, name in
                 (line.split() for line in (release / "SHA256SUMS.txt").read_text(encoding="ascii").splitlines())}
    # Extract only the locally built release after verifying its published checksum format.
    from yt_dw.services.app_update import unpack_portable
    from yt_dw.services.updater import verify_payload

    verify_payload(payload, checksums[payload.name])
    portable = work / "Portable ภาษาไทย"
    unpack_portable(payload, portable)
    (portable / "Downloads").mkdir()
    user_file = portable / "Downloads" / "keep.txt"
    user_file.write_bytes(b"personal download fixture")
    (portable / "data").mkdir()
    state = portable / "data" / "settings.json"
    state.write_text(json.dumps({"paused": True, "concurrency": 1, "jobs": [{
        "id": "paused", "state": "queued", "request": {"url": "https://example.org/media", "mode": "mp3"}
    }]}), encoding="utf-8")
    backup = exercise(portable, payload, checksums[payload.name], success=True)
    assert (backup / APP_EXE).is_file(), work

    broken = work / "broken.zip"
    with zipfile.ZipFile(broken, "w") as fixture:
        for name in (APP_EXE, f"_internal/{HELPER}", "_internal/ui/index.html", "_internal/ui/player.html",
                     "tools/yt-dlp.exe", "tools/ffmpeg.exe", "tools/ffprobe.exe", "tools/deno.exe"):
            fixture.writestr("YT-DW/" + name, b"deliberately invalid executable fixture")
    before = hashlib.sha256((portable / APP_EXE).read_bytes()).digest()
    backup = exercise(portable, broken, hashlib.sha256(broken.read_bytes()).hexdigest(), success=False)
    assert not backup.exists(), work
    assert hashlib.sha256((portable / APP_EXE).read_bytes()).digest() == before, work
    assert user_file.read_bytes() == b"personal download fixture", work
    recovered = json.loads(state.read_text(encoding="utf-8"))
    assert recovered["paused"] and recovered["jobs"][0]["id"] == "paused", work
    print(f"PASS: packaged Portable restart, failed launch rollback, and preserved queue and downloads ({work})")


if __name__ == "__main__":
    main()
