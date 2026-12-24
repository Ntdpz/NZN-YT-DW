"""Render the owned desktop UI with Qt and verify responsiveness + JS states."""
import json
import os
import sys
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
from yt_dw import __version__


app = QApplication([])
window = Window()
window.bridge.queue = QueueState()
window.bridge.settings = {}
window.bridge.state_path = PROJECT_ROOT / "build" / "test-results" / "visual-settings.json"
window.setMinimumSize(0, 0)
window.show()
artifacts = PROJECT_ROOT / "build" / "test-results"
artifacts.mkdir(exist_ok=True)


def wait(milliseconds):
    loop = QEventLoop()
    QTimer.singleShot(milliseconds, loop.quit)
    loop.exec()


def js(source):
    results = []
    loop = QEventLoop()
    def callback(value):
        results.append(value)
        loop.quit()
    window.page.runJavaScript(source, callback)
    QTimer.singleShot(5000, loop.quit)
    loop.exec()
    if not results:
        raise RuntimeError("JavaScript evaluation timed out")
    return results[0]


wait(2000)
assert js('Boolean(backend)') is True, "QWebChannel failed to connect"
assert js('$("download").disabled') is False
assert js('options().start === "" && options().end === "" && $("range-end-value").textContent === "จนจบคลิป"') is True
assert js('timeValue("start")') == "00:00:00"
assert js('$("range-start-value").textContent') == "00:00:00"
contrast = json.loads(js('''JSON.stringify((()=>{
const ctx=document.createElement("canvas").getContext("2d",{willReadFrequently:true});
const root=getComputedStyle(document.documentElement);
function rgb(name){ctx.clearRect(0,0,1,1);ctx.fillStyle=root.getPropertyValue(name).trim();ctx.fillRect(0,0,1,1);return Array.from(ctx.getImageData(0,0,1,1).data).slice(0,3);}
function luminance(name){return rgb(name).map(v=>{v/=255;return v<=.04045?v/12.92:((v+.055)/1.055)**2.4;}).reduce((n,v,i)=>n+v*[.2126,.7152,.0722][i],0);}
return [
  ["--color-ink", "--color-surface", 4.5], ["--color-body", "--color-surface", 4.5],
  ["--color-muted", "--color-paper-2", 4.5], ["--color-accent-ink", "--color-accent", 4.5],
  ["--color-ink", "--color-hover", 4.5], ["--color-muted", "--color-accent-soft", 4.5],
  ["--color-accent-2", "--color-accent-2-soft", 4.5], ["--color-error", "--color-paper", 4.5],
  ["--color-error", "--color-error-soft", 4.5], ["--color-success", "--color-success-soft", 4.5],
  ["--color-log-ink", "--color-graphite", 4.5], ["--color-focus", "--color-paper", 3],
  ["--color-focus", "--color-surface", 3], ["--color-focus", "--color-accent-2-soft", 3],
  ["--color-control-rule", "--color-surface", 3], ["--color-accent-2", "--color-rule", 3],
].map(([fg,bg,min])=>{let a=luminance(fg),b=luminance(bg);return {fg,bg,min,ratio:(Math.max(a,b)+.05)/(Math.min(a,b)+.05)};});
})())'''))
assert all(pair["ratio"] >= pair["min"] for pair in contrast), contrast
scheme = js('matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light"')
assert js('getComputedStyle(document.documentElement).colorScheme') == scheme
window.view.grab().save(str(artifacts / f"ui-theme-{scheme}.png"))
print(f"PASS ({scheme}): text, accent, status, log, input boundaries and focus contrast")
for width in (320, 375, 414, 768, 1180):
    window.resize(width, 900)
    wait(300)
    diagnostics = json.loads(js('JSON.stringify({width:innerWidth,scroll:document.documentElement.scrollWidth,fonts:document.fonts.status,wrapped:Array.from(document.querySelectorAll("button")).filter(b=>b.offsetHeight>0 && getComputedStyle(b).whiteSpace!=="nowrap").map(b=>b.id)})'))
    assert diagnostics["scroll"] <= diagnostics["width"], diagnostics
    assert not diagnostics["wrapped"], diagnostics
    window.view.grab().save(str(artifacts / f"ui-{width}.png"))
    print("PASS viewport", diagnostics)

# Fixed shell must fit controls, including the application's smallest window.
for width, height in ((540, 650), (768, 650), (960, 650), (1180, 650), (1180, 820), (1280, 720), (1536, 864), (320, 900)):
    window.resize(width, height)
    wait(250)
    for pane in ("controls", "activity"):
        js('switchPane(' + json.dumps(pane) + ')')
        wait(80)
        diagnostics = json.loads(js('''JSON.stringify((()=>{
const panel=document.querySelector(document.body.dataset.pane==="activity"?".activity":".controls");
const ids=document.body.dataset.pane==="activity"?["queue-manage-open","open-folder"]:["url","paste","next-step"];
const bounds=panel.getBoundingClientRect();
return {width:innerWidth,height:innerHeight,pageHeight:document.documentElement.scrollHeight,panelHeight:panel.clientHeight,panelScroll:panel.scrollHeight,clipped:ids.filter(id=>{const r=$(id).getBoundingClientRect();return r.top<bounds.top || r.bottom>bounds.bottom+1 || r.left<0 || r.right>innerWidth;})};
})())'''))
        assert diagnostics["pageHeight"] <= diagnostics["height"], diagnostics
        assert diagnostics["panelScroll"] <= diagnostics["panelHeight"] + 1, diagnostics
        assert not diagnostics["clipped"], diagnostics
    js('switchPane("controls")')
    wait(150)
    window.view.grab().save(str(artifacts / f"ui-fixed-{width}x{height}.png"))
    print("PASS fixed shell", width, height)

# Check realistic content, errors and active settings at the minimum size too.
js('$("url").value="https://example.com/video";renderMetadata({title:"เพลงตัวอย่างที่มีชื่อยาวสำหรับตรวจหน้าจอ",author:"ผู้ร้อง",source:"YouTube",duration:180});setTime("start",30);setTime("end",120);rangeStatus();$("save-thumbnail").checked=true;advancedStatus()')
js('renderQueue({paused:false,concurrency:2,jobs:[{id:"layout",title:"เพลงตัวอย่าง",request:{url:"https://example.com/video",mode:"mp3",quality:"best",folder:"D:/Downloads"},state:"running",progress:50,speed:1048576,eta:10,logs:[],files:[]}]});notice("ลิงก์นี้ไม่รองรับ ลองคัดลอกลิงก์จากหน้าคลิปอีกครั้ง")')
for width, height in ((540, 650), (768, 650), (1180, 650), (1180, 780), (1180, 820), (1280, 800)):
    window.resize(width, height)
    wait(300)
    for pane in ("controls", "activity"):
        js('switchPane(' + json.dumps(pane) + ')')
        wait(100)
        diagnostics = json.loads(js('''JSON.stringify((()=>{const panel=document.querySelector(document.body.dataset.pane==="activity"?".activity":".controls");return {width:innerWidth,height:innerHeight,panelHeight:panel.clientHeight,panelScroll:panel.scrollHeight};})())'''))
        assert diagnostics["panelScroll"] <= diagnostics["panelHeight"] + 1, diagnostics
    wait(300)
    window.view.grab().save(str(artifacts / f"ui-friendly-active-{width}x{height}.png"))
print("PASS filled preview, options, active queue and error at short window sizes")
window.view.grab().save(str(artifacts / f"ui-queue-theme-{scheme}.png"))
js('renderQueue({paused:false,concurrency:2,jobs:[]});notice("");$("preview").dataset.loaded="false";switchPane("controls");setTime("start",0);setTime("end",null);rangeStatus();$("save-thumbnail").checked=false;advancedStatus()')

window.resize(1180, 820)
wait(250)
assert js('!$("advanced-open").getClientRects().length && !$("queue-pause").getClientRects().length') is True
js('$("command-open").click(); $("advanced-open").click()')
assert js('$("advanced-dialog").open') is True
assert js('!$("commands").open') is True
js('$("range-end").click()')
assert js('$("time-dialog").open') is True
assert js('$("time-minutes").dataset.value') == "3", "Manual end should suggest clip duration"
js('$("time-close").click()')
assert js('$("time-dialog").open') is False
wait(200)
assert js('options().end') == "", "Closing the picker must preserve until-end"
js('$("range-end").click();$("wheel-minutes-3").click();$("time-apply").click()')
assert js('timeSeconds("end")') == 180
assert js('$("time-dialog").open') is False
wait(200)
js('setTime("start",30);setTime("end",120);rangeStatus();$("save-thumbnail").checked=true;')
window.resize(1182, 820)
wait(200)
window.resize(1180, 820)
wait(400)
assert js('Math.abs($("range-start").getBoundingClientRect().top-$("range-end").getBoundingClientRect().top)<1') is True
window.view.grab().save(str(artifacts / "ui-time-dropdowns.png"))
js('$("advanced-close").click()')
wait(150)
assert js('$("advanced-count").textContent') == "2 ตัวเลือก"
assert js('options().start') == "00:00:30"
assert js('options().end') == "00:02:00"
assert js('options().thumbnail') is True
js('setTime("start",0);setTime("end",null);rangeStatus();$("save-thumbnail").checked=false;$("queue-manage-open").click();$("log-open").click()')
assert js('$("job-details").open') is True
js('$("log-close").click();$("queue-manage-close").click()')
print("PASS secondary dialogs and settings retained after closing")
assert js('kind()') == "audio"
assert js('$("file-format").value') == "mp3"
assert js('parseFloat(getComputedStyle(document.body).fontSize)') >= 18
assert js('parseFloat(getComputedStyle($("download")).fontSize)') >= 22
js('$("queue-manage-open").click()')
assert js('$("queue-manage").open') is True
js('$("queue-manage-close").click()')
print("PASS MP3 default, large readable type, queue management dialog")
window.resize(320, 900)
wait(250)
for dialog in ("advanced-dialog", "queue-manage", "collection", "job-details", "commands", "paused-download", "time-dialog"):
    js('$(' + json.dumps(dialog) + ').showModal()')
    wait(100)
    diagnostics = json.loads(js('''JSON.stringify((()=>{const d=document.querySelector("dialog[open]");return {id:d.id,width:d.clientWidth,scroll:d.scrollWidth,buttons:[...d.querySelectorAll("button")].filter(b=>b.getBoundingClientRect().right>innerWidth).map(b=>b.id)};})())'''))
    assert diagnostics["scroll"] <= diagnostics["width"], diagnostics
    assert not diagnostics["buttons"], diagnostics
    js('$(' + json.dumps(dialog) + ').close()')
window.resize(1180, 820)
wait(250)
print("PASS secondary dialogs at 320px")

assert js('$("app-version").textContent') == f"v{__version__}"
window.resize(540, 650)
wait(250)
js('switchPane("controls");receive(JSON.stringify({kind:"enqueued",data:{count:1}}))')
assert js('document.body.dataset.pane === "controls" && $("notice").textContent.includes("1")') is True
js('notice("");$("view-controls").dispatchEvent(new KeyboardEvent("keydown",{key:"ArrowRight"}))')
assert js('document.activeElement.id === "view-activity" && $("view-controls").tabIndex === -1') is True
js('$("view-activity").dispatchEvent(new KeyboardEvent("keydown",{key:"Home"}))')
assert js('document.activeElement.id === "view-controls"') is True
js('appUpdate({state:"available",current:"3.2.2",version:"3.3.0",asset:"YT-DW-Windows-x64.zip"})')
assert js('$("app-update-dialog").open && $("app-update-next").textContent === "v3.3.0"') is True
assert js('document.activeElement.id') == "app-update-later"
assert js('$("app-update-dialog").scrollWidth <= $("app-update-dialog").clientWidth') is True
wait(200)
window.view.grab().save(str(artifacts / f"ui-app-update-{scheme}.png"))
js('appUpdate({state:"downloading"});appUpdate({state:"progress",percent:50})')
assert js('$("app-update-later").disabled && !$("app-update-progress").hidden && $("app-update-progress").value === 50 && !$("app-update-status").textContent.includes("%")') is True
js('appUpdate({state:"progress",percent:100})')
assert js('$("app-update-progress").hidden && $("app-update-status").textContent.includes("SHA-256")') is True
js('appUpdate({state:"apply-error",message:"SHA-256 ไม่ตรง"})')
assert js('document.activeElement.id') == "app-update-apply"
js('$("app-update-later").click()')
wait(100)
assert js('!$("app-update-dialog").open && document.activeElement.id === "command-open"') is True
assert js('!$("update") && $("app-update-check").textContent === "ตรวจสอบอัปเดต"') is True
js('appUpdate({state:"check-error",message:"app unavailable",tool:{current:"2026.08.19",version:"2026.12.12",newer:true,available:true}})')
assert js('$("app-update-apply").dataset.action === "tool" && $("tool-update-status").textContent.includes("2026.12.12")') is True
js('appUpdate({state:"tool-installing",tool:{available:true}})')
assert js('$("app-update-apply").hidden && $("app-update-later").disabled') is True
js('appUpdate({state:"current",tool:{current:"2026.12.12",version:"2026.12.12"},toolMessage:"อัปเดต yt-dlp แล้ว"})')
assert js('$("app-update-apply").hidden && !$("app-update-later").disabled') is True
js('$("app-update-later").click()')
window.resize(1180, 820)
wait(250)
print("PASS app version, update dialog, progress, error and keyboard focus")

assert js('$("url").value="file:///secret";validUrl()') is False
assert js('$("url").value="https://www.youtube.com/watch?v=test";validUrl()') is True
js('$("command-open").click()')
assert js('$("commands").open') is True
js('$("commands").close();document.querySelector("[value=audio]").click()')
assert js('$("quality").disabled') is True
js('document.querySelector("[value=video]").click()')
assert js('$("quality").disabled') is False
js('receive(JSON.stringify({kind:"started",data:{action:"analyze"}}))')
assert js('!$("download").disabled && !$("cancel").hidden && $("analyze").disabled') is True
js('receive(JSON.stringify({kind:"result",data:{action:"analyze",state:"cancelled"}}))')
js('receive(JSON.stringify({kind:"queue",data:{paused:false,concurrency:2,jobs:[{id:"visual",title:"ตัวอย่างคิว",request:{url:"https://example.com/v",mode:"mp4",quality:"720",folder:"D:/Downloads"},state:"running",progress:50,speed:1048576,eta:10,logs:[],files:[]}]}}))')
assert js('document.querySelector(".job-track").getAttribute("aria-valuenow")') == "50"
window.view.grab().save(str(artifacts / "ui-progress.png"))
js('receive(JSON.stringify({kind:"queue",data:{paused:true,concurrency:2,jobs:[]}}))')
assert js('!$("download").disabled && $("cancel").hidden') is True
js('receive(JSON.stringify({kind:"result",data:{action:"analyze",state:"error",message:"ERROR: Unsupported URL"}}))')
assert js('$("notice").textContent.includes("รองรับ")') is True
window.view.grab().save(str(artifacts / "ui-error.png"))
js('document.querySelector("[value=thumbnail]").click()')
assert js('$("range-start").disabled && $("audio-track").disabled') is True
print("PASS: bridge, batch validation, palette, all format toggles, concurrent add, job progress, metadata cancel, errors")
window.close()
