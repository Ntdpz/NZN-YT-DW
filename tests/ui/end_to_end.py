"""Exercise QWebChannel -> QThread -> real yt-dlp -> FFmpeg -> UI history."""
import functools
import http.server
import json
import os
import subprocess
import sys
import threading
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--disable-gpu")
os.environ.setdefault("QT_QUICK_BACKEND", "software")
PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "src"))
from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtWidgets import QApplication
from yt_dw.app import Window
from yt_dw.core.queue import QueueState
from yt_dw.services.downloader import find_tool

root = PROJECT_ROOT / "build" / "test-results"
source_dir = root / "youtube"
source = next(source_dir.glob("*.mp4"))
server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(source_dir)))
threading.Thread(target=server.serve_forever, daemon=True).start()
from urllib.parse import quote
url = f"http://127.0.0.1:{server.server_port}/" + quote(source.name)
app = QApplication([])
window = Window()
window.bridge.queue = QueueState()
window.bridge.folder = str(root / "ui-downloads")
window.bridge.state_path = root / "ui-settings.json"
window.bridge.settings = {}
window.resize(1280, 800)
window.show()


def js(source):
    result = []
    loop = QEventLoop()
    window.page.runJavaScript(source, lambda value: (result.append(value), loop.quit()))
    QTimer.singleShot(5000, loop.quit)
    loop.exec()
    assert result, "JavaScript timeout"
    return result[0]


def wait(ms):
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


def run_action(script, expected):
    js('window.__lastResult=null;' + script)
    result = None
    for _ in range(250):
        wait(200)
        result = json.loads(js('JSON.stringify(window.__lastResult)'))
        if result:
            break
    assert result and result["state"] == "success" and result["action"] == expected, result
    print("PASS UI action:", expected)
    wait(300)
    return result


try:
    wait(2000)
    assert js("Boolean(backend)") is True
    js('window.__events=[];backend.message.connect((raw)=>{const event=JSON.parse(raw);window.__events.push(event.kind);if(event.kind==="result")window.__lastResult=event.data;if(event.kind==="job-result")window.__lastResult={...event.data,action:"download"};})')
    window.bridge.emit("notice", "bridge-check")
    wait(500)
    print("Signal check:", js('JSON.stringify(window.__events)'), js('$("notice").textContent'))
    run_action('$("url").value=' + json.dumps(url) + ';$("command-open").click();$("analyze").click()', "analyze")
    run_action('$("next-step").click();document.querySelector("[value=audio]").click();$("next-step").click();$("download").click()', "download")
    badge_value = js('$("state-badge").textContent')
    print("UI state:", repr(badge_value), "log:", js('$("log").textContent')[-600:])
    print("Received events:", js('JSON.stringify(window.__events)'))
    assert badge_value == "เสร็จแล้ว"
    assert len(window.bridge.settings["history"]) == 1
    assert js('$("download").disabled') is False
    assert (root / "ui-settings.json").is_file()
    assert js('$("download").getBoundingClientRect().bottom <= innerHeight') is True
    # Select seconds through the real UI controls and verify the delivered cut.
    cut = run_action('$("command-open").click();$("advanced-open").click();$("range-start").click();$("wheel-seconds-1").click();$("time-apply").click();$("range-end").click();$("wheel-hours-0").click();$("wheel-minutes-0").click();$("wheel-seconds-3").click();$("time-apply").click();$("advanced-close").click();$("download").click()', "download")
    audio = next(path for path in cut["files"] if path.endswith(".mp3"))
    probe = subprocess.run([find_tool("ffprobe"), "-v", "error", "-show_format", "-of", "json", audio], capture_output=True, text=True, encoding="utf-8", check=True)
    seconds = float(json.loads(probe.stdout)["format"]["duration"])
    assert abs(seconds - 2) < .2, seconds
    assert len(window.bridge.settings["history"]) == 2
    print("PASS time selects: actual 1–3s audio cut, duration", seconds)
    js('window.scrollTo(0,60)')
    wait(350)
    window.view.grab().save(str(root / "ui-success.png"))
    print("PASS: final file, persisted history, unlocked controls, CTA visible at 1280x800")
finally:
    window.close()
    server.shutdown()
    server.server_close()
