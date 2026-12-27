"""Qt UI: one-page layout, automatic preview, and stale preview handling."""
import os
import sys
from pathlib import Path
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--disable-gpu")
PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "src"))
from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtWidgets import QApplication
from yt_dw.app import Window
from yt_dw.core.queue import QueueState

def wait(ms=200):
    loop = QEventLoop(); QTimer.singleShot(ms, loop.quit); loop.exec()

def js(code):
    result = []; loop = QEventLoop()
    def done(value): result.append(value); loop.quit()
    window.page.runJavaScript(code, done); QTimer.singleShot(5000, loop.quit); loop.exec()
    assert result, "JavaScript timed out"
    return result[0]

app = QApplication([]); window = Window(); window.setMinimumSize(0, 0)
artifacts = PROJECT_ROOT / "build" / "test-results"; artifacts.mkdir(parents=True, exist_ok=True)
window.bridge.queue = QueueState(); window.bridge.settings = {}; window.bridge.state_path = artifacts / "step-flow-settings.json"
window.show(); wait(1800)

assert js('["url","preview","download","queue-list"].every(id => $(id).getClientRects().length)') is True

# Stub the existing bridge so the check needs no network or installed tools.
js('''
window.originalBackend = backend;
window.previewRequests = [];
backend = {start: payload => previewRequests.push(JSON.parse(payload)), previewLayout: () => {}};
available = true;
''')
first = "https://youtu.be/983bBbJx0Mk"
second = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
js(f'receive(JSON.stringify({{kind:"clipboard",data:"{first}"}}))')
wait(500)
assert js('previewRequests.map(item => item.url).join()') == first
js(f'receive(JSON.stringify({{kind:"started",data:{{action:"analyze",url:"{first}"}}}}))')
assert js('$("video-title").textContent.includes("กำลังอ่าน")') is True

js(f'$("url").value="{second}";$("url").dispatchEvent(new Event("input"))')
wait(500)
assert js('previewRequests.length') == 1
js(f'receive(JSON.stringify({{kind:"result",data:{{action:"analyze",state:"success",url:"{first}",metadata:{{title:"Stale"}}}}}}))')
assert js('$("video-title").textContent !== "Stale" && $("play-preview").hidden') is True
assert js('previewRequests.at(-1).url') == second
js(f'receive(JSON.stringify({{kind:"result",data:{{action:"analyze",state:"success",url:"{second}",metadata:{{title:"Current",duration:90}}}}}}))')
assert js('$("video-title").textContent === "Current" && $("video-meta").textContent.includes("1:30") && !$("play-preview").hidden') is True

js('$("url").value="https://example.com/video";$("url").dispatchEvent(new Event("input"))')
wait(500)
assert js('previewRequests.length === 2 && $("play-preview").hidden') is True

window.resize(540, 650)
wait(250)
assert js('getComputedStyle($("queue-jump")).display !== "none"') is True
js('$("queue-jump").click()')
assert js('document.activeElement === $("activity-heading") && document.querySelector("main").scrollTop > 0') is True
js('backend = originalBackend')
window.close()
print("PASS one-page flow, automatic preview, stale response handling and keyboard focus on the queue")
