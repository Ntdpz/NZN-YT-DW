"""Qt UI: wheel interaction, cancel/apply, EOF, bounds and resetting settings."""
import json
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
    loop=QEventLoop();QTimer.singleShot(ms,loop.quit);loop.exec()

def js(code):
    result=[];loop=QEventLoop()
    def done(value): result.append(value);loop.quit()
    window.page.runJavaScript(code,done);QTimer.singleShot(5000,loop.quit);loop.exec()
    assert result,"JavaScript timed out"
    return result[0]

app=QApplication([]);window=Window();window.setMinimumSize(0,0)
artifacts=PROJECT_ROOT / "build" / "test-results";artifacts.mkdir(exist_ok=True)
window.bridge.queue=QueueState();window.bridge.settings={};window.bridge.state_path=artifacts / "time-picker-settings.json"
window.show();wait(1800)
original_folder=window.bridge.folder
js('$("advanced-open").click()')
assert js('$("advanced-reset").disabled')
js('$("range-start").click()');wait()
assert js('$("time-dialog").open && $("time-until-label").hidden')
assert not js('/AM|PM/.test($("time-dialog").textContent)')
js('$("wheel-hours-1").click();$("wheel-minutes-30").click();$("wheel-seconds-45").click()');wait()
assert js('$("time-preview").textContent') == "01:30:45"
js('$("time-cancel").click()');wait()
assert js('timeSelections.start') == 0
js('$("range-start").click()');wait()
js('$("time-seconds").scrollTop=17*wheelRowHeight("seconds")');wait(400)
assert js('draftTime.seconds') == 17
js('$("time-minutes").dispatchEvent(new KeyboardEvent("keydown",{key:"ArrowDown",bubbles:true}))');wait()
assert js('draftTime.minutes') == 1
js('$("time-apply").click()');wait()
assert js('options().start') == "00:01:17"
js('metadataDuration=180;$("range-end").click()');wait()
assert js('$("time-until-end").checked && draftTime.minutes===3')
js('$("time-apply").click()');wait()
assert js('options().end') == ""
js('$("range-end").click();$("wheel-minutes-1").click();$("wheel-seconds-30").click()');wait()
assert not js('$("time-until-end").checked')
js('$("time-apply").click()');wait()
assert js('options().end') == "00:01:30"
js('$("range-end").click();$("time-seconds").dispatchEvent(new KeyboardEvent("keydown",{key:"End",bubbles:true}));$("time-seconds").dispatchEvent(new KeyboardEvent("keydown",{key:"ArrowDown",bubbles:true}))');wait()
assert js('draftTime.seconds') == 59
js('$("time-close").click()');wait()
assert js('options().end') == "00:01:30"
js('setTime("end",5);rangeStatus();advancedStatus()')
assert js('$("range-end").getAttribute("aria-invalid")') == "true"
js('$("advanced-reset").click()')
assert js('options().start==="" && options().end==="" && $("range-end").getAttribute("aria-invalid")==="false"')
js('$("advanced-close").click();document.querySelector("[value=video]").click();$("advanced-open").click();$("file-format").value="mkv";$("quality").value="720";$("audio-track").value="lang:en";$("save-thumbnail").checked=true;setTime("start",30);setTime("end",120);rangeStatus();qualityHelp();advancedStatus()')
js('$("advanced-reset").click()');wait()
assert json.loads(js('JSON.stringify(options())')) == {"mode":"mp4","quality":"best","start":"","end":"","thumbnail":False,"embed":False,"language":"","track":""}
assert js('kind()') == "video"
assert js('$("advanced-feedback").hidden') is False
assert js('$("advanced-reset").disabled && $("advanced-count").hidden')
assert window.bridge.folder == original_folder and not window.bridge.queue.jobs
js('$("range-start").click();$("wheel-hours-1").click();$("wheel-minutes-30").click()');wait()
for width,height in ((320,650),(375,650),(414,650),(540,650),(768,650),(1180,820)):
    window.resize(width,height);wait(300)
    result=json.loads(js('JSON.stringify((()=>{const d=$("time-dialog"),r=d.getBoundingClientRect();return {width:innerWidth,height:innerHeight,left:r.left,right:r.right,top:r.top,bottom:r.bottom,content:d.scrollHeight,box:d.clientHeight,wheels:[...d.querySelectorAll(".time-wheel")].map(w=>({rows:w.clientHeight/wheelRowHeight(w.id.replace("time-","")),value:w.dataset.value,selected:w.querySelectorAll("[aria-selected=true]").length}))};})())'))
    assert result["left"]>=0 and result["right"]<=width and result["top"]>=0 and result["bottom"]<=height,result
    assert result["content"]<=result["box"]+1,result
    assert all(wheel["selected"]==1 and wheel["rows"]==5 for wheel in result["wheels"]),result
    window.view.grab().save(str(artifacts / f"time-wheel-{width}x{height}.png"))
js('$("time-cancel").click();$("range-end").click()');wait()
window.resize(320,650);wait()
assert js('$("time-dialog").getBoundingClientRect().bottom<=innerHeight && $("time-dialog").scrollHeight<=$("time-dialog").clientHeight+1')
assert js('$("time-until-end").checked')
js('$("time-cancel").click();$("range-start").click()');wait()
js('$("time-cancel").click();$("advanced-close").click();document.querySelector("[value=audio]").click();$("advanced-open").click();$("file-format").value="m4a";$("file-format").dispatchEvent(new Event("change"))')
assert js('!$("embed-cover").disabled')
js('$("embed-cover").click()');assert js('options().embed===true && options().mode==="m4a"')
assert js('!$("advanced-count").hidden')
js('$("file-format").value="wav";$("file-format").dispatchEvent(new Event("change"))')
assert js('$("embed-cover").disabled && !$("embed-cover").checked && options().embed===false')
js('$("file-format").value="mp3";$("file-format").dispatchEvent(new Event("change"));$("embed-cover").click();$("advanced-close").click();document.querySelector("[value=video]").click()')
assert js('$("embed-cover").disabled && options().embed===false')
js('$("advanced-open").click();$("range-start").click()');wait()
js('$("time-cancel").click();$("advanced-close").click();document.querySelector("[value=thumbnail]").click();$("advanced-open").click()')
assert js('$("range-start").disabled && $("range-end").disabled')
js('$("range-start").click()');assert not js('$("time-dialog").open')
window.close();wait()
print("PASS: HH/MM/SS wheel scroll/click/keyboard, cancel/apply, until-end, bounds, disabled image mode and reset preserving mode/folder/queue")
