"""Verify the real public Windows update in an isolated hosted runner."""
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import socket
import subprocess
import time
from urllib.request import urlopen
import winreg
import zipfile

from PySide6.QtCore import QStandardPaths
from websocket import WebSocketException, create_connection
from app_update_portable import close_app

OLD = "v3.3.0"
NEW = "v3.3.1"
BASE = Path("build/v330-baseline").resolve()
RECEIPT = Path("build/v331-public-upgrade-evidence.json")
ROOT = Path("build/public-upgrade").resolve()
ASSETS = {
    "installer": "YT-DW-Setup-x64.exe",
    "portable": "YT-DW-Windows-x64.zip",
    "single": "YT-DW-Single-x64.exe",
}
REGISTRY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\{8E82FAF1-557E-4875-9853-47B7C33F120B}_is1"
FIXTURE = b"Disposable Windows release verification fixture"
HIDDEN = subprocess.CREATE_NO_WINDOW


def read_version():
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, REGISTRY, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as key:
        return "v" + winreg.QueryValueEx(key, "DisplayVersion")[0], Path(winreg.QueryValueEx(key, "InstallLocation")[0]).resolve()


def free_port():
    with socket.socket() as server:
        server.bind(("127.0.0.1", 0))
        return server.getsockname()[1]


def call(page, expression):
    with closing(create_connection(page, timeout=4, suppress_origin=True)) as ws:
        ws.send(json.dumps({"id": 1, "method": "Runtime.evaluate", "params": {"expression": expression, "returnByValue": True}}))
        while True:
            response = json.loads(ws.recv())
            if response.get("id") == 1:
                result = response["result"]
                if result.get("exceptionDetails"):
                    raise ValueError(result["exceptionDetails"]["text"])
                return result["result"].get("value")


def wait_for(func, name, seconds=180):
    deadline = time.monotonic() + seconds
    detail = None
    while time.monotonic() < deadline:
        try:
            result = func()
            if result:
                return result
        except (OSError, WebSocketException, ValueError, KeyError) as error:
            detail = f"{type(error).__name__}: {error}"
        time.sleep(0.5)
    raise TimeoutError(f"{name}: {detail}")


def current_page(port, version):
    with urlopen(f"http://127.0.0.1:{port}/json/list", timeout=2) as response:
        targets = json.load(response)
    for target in targets:
        if target.get("type") != "page" or not target.get("url", "").endswith("/ui/index.html"):
            continue
        url = target["webSocketDebuggerUrl"]
        version_seen = call(url, 'typeof backend !== "undefined" && backend && document.getElementById("app-version").textContent')
        if version_seen == version:
            return url


def prepare(mode, asset, downloads):
    work = ROOT / mode
    work.mkdir()
    if mode == "installer":
        try:
            read_version()
        except FileNotFoundError:
            pass
        else:
            raise RuntimeError("The disposable runner already has a YT-DW installation")
        subprocess.run([str(asset), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/SP-", "/NORESTART",
                        f"/DIR={work}", "/TASKS="], timeout=300, creationflags=HIDDEN, check=True)
        assert read_version() == (OLD, work)
        executable = work / "YT-DW.exe"
    elif mode == "portable":
        with zipfile.ZipFile(asset) as archive:
            archive.extractall(work)
        work /= "YT-DW"
        executable = work / "YT-DW.exe"
    else:
        executable = work / asset.name
        executable.write_bytes(asset.read_bytes())
    personal = work / "Downloads" / "saved.txt"
    personal.parent.mkdir()
    personal.write_bytes(FIXTURE)
    state = work / "data" / "settings.json"
    state.parent.mkdir(exist_ok=True)
    state.write_text(json.dumps({
        "paused": True, "concurrency": 1, "folder": str(downloads), "folder_is_default": True,
        "jobs": [{"id": "release-test-paused", "title": "Paused release fixture", "state": "queued",
                  "progress": 0, "logs": [], "files": [], "request": {
                      "url": "https://example.org/video", "mode": "mp3", "quality": "best",
                      "folder": str(downloads),
                  }}],
    }), encoding="utf-8")
    return executable, state, personal


def verify(mode, asset, downloads):
    executable, state, personal = prepare(mode, asset, downloads)
    port = free_port()
    env = {**os.environ, "QTWEBENGINE_REMOTE_DEBUGGING": f"127.0.0.1:{port}",
           "QTWEBENGINE_CHROMIUM_FLAGS": "--disable-gpu"}
    launched = subprocess.Popen([str(executable)], cwd=executable.parent, env=env)
    try:
        page = wait_for(lambda: current_page(port, OLD), f"{mode} old ready")
        call(page, 'document.getElementById("app-update-check").click()')
        def offer():
            result = call(page, '({ asset: document.getElementById("app-update-asset").textContent, current: document.getElementById("app-update-current").textContent, next: document.getElementById("app-update-next").textContent })')
            return result if result and result["next"] and result["asset"] else None
        shown = wait_for(offer, f"{mode} update offer", 100)
        assert shown == {"asset": ASSETS[mode], "current": OLD, "next": NEW}, shown
        print(mode, shown, flush=True)
        call(page, 'document.getElementById("app-update-apply").click()')
        updated = wait_for(lambda: current_page(port, NEW), f"{mode} updated ready", 400)
        assert launched.poll() is not None
        restored = call(updated, '({paused:queue.paused, ids:queue.jobs.map(job=>job.id), folder:document.getElementById("folder").title})')
        assert restored["paused"] and restored["ids"] == ["release-test-paused"], restored
        assert Path(restored["folder"]).resolve() == downloads, restored
        assert personal.read_bytes() == FIXTURE
        saved = json.loads(state.read_text(encoding="utf-8"))
        assert saved["folder_is_default"] and saved["paused"], saved
        if mode == "installer":
            assert read_version() == (NEW, executable.parent)
        assert wait_for(lambda: close_app(executable), f"{mode} updated window at same path", 45)
        return {"mode": mode, **shown, "same_path": True, "queue_paused": True,
                "sample_file_preserved": True, "default_downloads_preserved": True}
    finally:
        close_app(executable)
        if launched.poll() is None:
            launched.terminate()


ROOT.mkdir(parents=True)
downloads = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DownloadLocation)).resolve()
checksums = {name: digest for digest, name in (line.split() for line in (BASE / "SHA256SUMS.txt").read_text(encoding="ascii").splitlines())}
results = []
for mode, filename in ASSETS.items():
    path = BASE / filename
    with path.open("rb") as stream:
        assert hashlib.file_digest(stream, "sha256").hexdigest() == checksums[filename], filename
    results.append(verify(mode, path, downloads))
    RECEIPT.write_text(json.dumps(results, indent=2), encoding="utf-8")
print("PASS: v3.3.0 to v3.3.1 using the public application updater in all three forms")

