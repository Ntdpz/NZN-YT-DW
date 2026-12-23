"""Qt UI: one-step-at-a-time flow, gated Next, rail states and no automatic tab switch."""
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

# Initial state: only step 1 is visible and later steps are disabled.
assert js('!$("panel-1").hidden && $("panel-2").hidden && $("panel-3").hidden') is True
assert js('document.querySelector(".step[data-step=\\"2\\"]").disabled') is True
assert js('$("back").hidden && !$("next-step").hidden && $("download").hidden') is True

# Next is blocked without a valid link, and focus stays on the input.
js('$("next-step").click()'); wait(100)
assert js('!$("panel-1").hidden && $("panel-2").hidden') is True

# A valid link unlocks step 2 and the rail.
js('$("url").value="https://www.youtube.com/watch?v=dQw4w9WgXcQ";$("url").dispatchEvent(new Event("input"))'); wait(50)
js('$("next-step").click()'); wait(150)
assert js('$("panel-2").hidden === false && $("panel-1").hidden') is True
assert js('document.querySelector(".step[data-step=\\"2\\"]").getAttribute("aria-current")') == "step"
assert js('document.querySelector(".step[data-step=\\"3\\"]").disabled') is True

# Step 3 shows the fixed download button and the chosen type; Back returns to step 2.
js('document.querySelector("[value=video]").click()'); wait(50)
js('$("next-step").click()'); wait(150)
assert js('$("panel-3").hidden === false && $("download").hidden === false && $("next-step").hidden') is True
assert js('$("chosen").textContent.startsWith("วิดีโอ")') is True
js('$("back").click()'); wait(100)
assert js('$("panel-2").hidden === false && $("download").hidden') is True

# Rail buttons jump to reached steps only.
js('document.querySelector(".step[data-step=\\"1\\"]").click()'); wait(100)
assert js('!$("panel-1").hidden && $("back").hidden') is True
assert js('document.querySelector(".step[data-step=\\"3\\"]").disabled') is False

# Narrow layout: the Results tab is available and tab changes are user-driven only.
window.resize(540, 650); wait(300)
assert js('document.body.dataset.pane') == "controls"
js('receive(JSON.stringify({kind:"enqueued",data:{count:1}}))'); wait(100)
assert js('document.body.dataset.pane') == "controls"
js('$("view-activity").click()'); wait(100)
assert js('document.body.dataset.pane') == "activity"
window.resize(1180, 820); wait(300)
assert js('getComputedStyle(document.querySelector(".view-tabs")).display') == "none"
assert js('!$("controls-pane").hidden && getComputedStyle($("activity-pane")).display !== "none"') is True
window.close(); wait()
print("PASS step flow: one visible step, gated Next, Back/rail, fixed Download, and no automatic results tab switch")
