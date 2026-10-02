"""Real MP4 through the UI: restored paused queue, duplicate link, resume choice."""
import functools
import http.server
import json
import os
import subprocess
import sys
import threading
from pathlib import Path
from urllib.parse import quote

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--disable-gpu")
os.environ.setdefault("QT_QUICK_BACKEND", "software")
PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "src"))
from yt_dw.services import network
network.PUBLIC_POLICY = network.NetworkPolicy(test_loopback=True)
from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtWidgets import QApplication
from yt_dw.services.downloader import find_tool
from yt_dw.app import Window
from yt_dw.core.queue import QueueState

artifacts = PROJECT_ROOT / "build" / "test-results"
live = "--live-user-clip" in sys.argv
server = None
if live:
    saved = json.loads((PROJECT_ROOT / "dist/YT-DW/data/settings.json").read_text(encoding="utf-8"))
    url = saved["jobs"][-1]["request"]["url"]
else:
    source_dir = artifacts / "youtube"
    sys.path.insert(0, str(PROJECT_ROOT / "scripts" / "dev"))
    from media_fixture import sample_video
    source = sample_video()
    source_dir = source.parent
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(source_dir)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}/" + quote(source.name)

name = "video-recovery-live" if live else "video-recovery-local"
folder = artifacts / name
folder.mkdir(exist_ok=True)
request = {"url": url, "folder": str(folder.resolve()), "mode": "mp4", "quality": "best",
           "start": "", "end": "", "thumbnail": False, "language": "", "track": ""}
original = QueueState()
original.add([(request, "ทดสอบวิดีโอที่รอคิว")])
app = QApplication([])
window = Window()
window.bridge.queue = QueueState(original.jobs, concurrency=2)
window.bridge.folder = request["folder"]
window.bridge.settings = {}
window.bridge.state_path = artifacts / (name + "-settings.json")
window.resize(1180, 820)
window.show()


def wait(ms):
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


def js(source):
    results = []
    loop = QEventLoop()
    window.page.runJavaScript(source, lambda value: (results.append(value), loop.quit()))
    QTimer.singleShot(5000, loop.quit)
    loop.exec()
    assert results, "JavaScript timeout"
    return results[0]


try:
    wait(1800)
    assert window.bridge.queue.paused and not window.bridge.workers
    js('document.querySelector("[value=video]").click();$("url").value=' + json.dumps(url) + ';$("download").click()')
    assert js('$("paused-download").open') is True
    assert len(window.bridge.queue.jobs) == 1 and not window.bridge.workers
    js('$("paused-download-close").click()')
    wait(200)
    assert window.bridge.queue.paused and len(window.bridge.queue.jobs) == 1
    # Invalid options must not unpause the existing queue.
    js('setTime("start",120);setTime("end",30);rangeStatus();$("download").click();$("paused-download-start").click()')
    wait(350)
    assert window.bridge.queue.paused and not window.bridge.workers
    assert js('$("notice").textContent.includes("สิ้นสุด")') is True
    js('setTime("start",0);setTime("end",null);rangeStatus();$("download").click()')
    wait(300)
    window.view.grab().save(str(artifacts / (name + "-paused.png")))
    js('$("paused-download-start").click()')
    job = window.bridge.queue.jobs[0]
    for _ in range(1800):
        if job["state"] in ("success", "error", "cancelled"):
            break
        wait(100)
    assert not window.bridge.queue.paused, "Start choice did not resume"
    assert len(window.bridge.queue.jobs) == 1, "Duplicate must resume the saved job without adding it twice"
    assert job["state"] == "success", {"state": job["state"], "error": job["error"], "logs": job["logs"]}
    path = next(Path(p) for p in job["files"] if Path(p).suffix == ".mp4")
    probe = subprocess.run([find_tool("ffprobe"), "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)], capture_output=True, text=True, encoding="utf-8", check=True)
    info = json.loads(probe.stdout)
    assert {s["codec_type"] for s in info["streams"]} >= {"audio", "video"}
    report = {"success": True, "source": "YouTube" if live else "local HTTP", "duplicate_resumed": True,
              "duration": info["format"]["duration"], "bytes": path.stat().st_size,
              "streams": [{k: s.get(k) for k in ("codec_type", "codec_name", "width", "height")} for s in info["streams"]], "path": str(path)}
    (artifacts / (name + "-result.json")).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    wait(350)
    window.view.grab().save(str(artifacts / (name + "-success.png")))
    print(json.dumps(report, ensure_ascii=False), flush=True)
    print("PASS restored pause, close without action, invalid settings stay paused, duplicate resumes, real MP4 contains audio and video", flush=True)
finally:
    window.close()
    while window.bridge.workers or window.bridge.worker:
        wait(100)
    if server:
        server.shutdown()
        server.server_close()
