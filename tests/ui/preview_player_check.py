"""Real embedded playback plus bridge, isolation, seek, pause and close checks."""
import json
import os
import sys
from pathlib import Path

os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--disable-gpu")
PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "src"))
from PySide6.QtCore import QEventLoop, QTimer, Qt, QPoint
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog
from yt_dw.app import Window
from yt_dw.desktop.player import youtube_video_id
from yt_dw.core.queue import QueueState


def wait(ms):
    loop = QEventLoop(); QTimer.singleShot(ms, loop.quit); loop.exec()


def js(page, code):
    values = []; loop = QEventLoop()
    def done(value):
        values.append(value); loop.quit()
    page.runJavaScript(code, done)
    QTimer.singleShot(5000, loop.quit); loop.exec()
    assert values, "JavaScript timed out"
    return values[0]


def until(predicate, seconds=35):
    for _ in range(seconds * 2):
        wait(500)
        if predicate(): return
    raise AssertionError("Player condition timed out")


for url in ("https://youtu.be/983bBbJx0Mk?x=1", "https://www.youtube.com/watch?v=983bBbJx0Mk&list=RD123", "https://youtube.com/shorts/983bBbJx0Mk", "https://youtube.com/live/983bBbJx0Mk"):
    assert youtube_video_id(url) == "983bBbJx0Mk"
for url in ("https://youtube.com.evil.com/watch?v=983bBbJx0Mk", "https://example.com/video", "https://youtube.com/watch?v=bad", "javascript:alert(1)"):
    try: youtube_video_id(url)
    except ValueError: pass
    else: raise AssertionError("Invalid URL accepted")

app = QApplication([])
window = Window()
window.bridge.queue = QueueState()
window.bridge.settings = {}
artifacts = PROJECT_ROOT / "build" / "test-results"
artifacts.mkdir(exist_ok=True)
window.bridge.state_path = artifacts / "preview-settings.json"
window.show(); wait(2000)
assert js(window.page, 'typeof backend.playPreview === "function"')
js(window.page, '''$("url").value="https://www.youtube.com/watch?v=983bBbJx0Mk";metadataUrl=$("url").value;renderMetadata({title:'"Soda Pop" Official Lyric Video',author:'Sony Pictures Animation',source:'YouTube',duration:170});''')
assert js(window.page, '!$("play-preview").hidden')
window.view.grab().save(str(artifacts / "ui-preview-play.png"))
js(window.page, '$("play-preview").click()')
until(lambda: window.preview_player is not None)
player = window.preview_player
until(lambda: player.isVisible())
assert not player.isWindow() and player.parentWidget() is window.view, "Playback must stay inside the main window"
assert not window.findChildren(QDialog), "Preview must not open a dialog"
page = player.player_page
assert page.webChannel() is None, "Remote player must have no download bridge"
try:
    until(lambda: player.last_report.get("ready") or player.last_report.get("error"))
except AssertionError:
    print("Player diagnostic:", player.last_report, js(page, 'JSON.stringify({url:location.href,report:window.playerReport,body:document.body.innerText,api:typeof YT})'),flush=True)
    window.grab().save(str(artifacts / "player-failure.png"))
    raise
assert not player.last_report.get("error"), player.last_report
assert js(page, 'typeof backend') == "undefined"
assert js(page, 'player.getPlayerState()') != 1, "Opening preview must not autoplay"
player.setFocus(); wait(300)
QTest.mouseClick(player.focusProxy(), Qt.MouseButton.LeftButton, pos=QPoint(player.width()//2,player.height()//2))
try:
    until(lambda: player.last_report.get("state") == 1)
except AssertionError:
    print("Playback diagnostic:",player.last_report, js(page, 'JSON.stringify({state:player.getPlayerState(),data:player.getVideoData(),time:player.getCurrentTime()})'),flush=True)
    window.grab().save(str(artifacts / "player-failure.png"))
    raise
wait(1500)
start = js(page, 'player.getCurrentTime()')
wait(2500)
end = js(page, 'player.getCurrentTime()')
assert end > start + 1, (start, end, player.last_report)
assert js(page, 'player.isMuted()') is False
js(page, 'player.seekTo(40,true)')
until(lambda: js(page, 'player.getCurrentTime()') >= 39)
js(page, 'player.pauseVideo()')
until(lambda: player.last_report.get("state") == 2)
window.grab().save(str(artifacts / "video-player.png"))
for width, height in ((320,900),(375,900),(414,900),(540,650),(768,650),(1180,650),(1180,820)):
    window.setMinimumSize(0,0); window.resize(width,height); wait(250)
    js(window.page, '$("inline-player").scrollIntoView({block:"nearest"})'); wait(250)
    result = json.loads(js(window.page, '''JSON.stringify({height:innerHeight,scroll:document.documentElement.scrollHeight,panel:$("controls-pane").clientHeight,content:$("controls-pane").scrollHeight,slot:$("player-slot").getBoundingClientRect().toJSON(),button:$("download").getBoundingClientRect().toJSON()})'''))
    assert result["scroll"] <= result["height"], result
    assert player.isVisible() and player.height() >= 200, result
    window.grab().save(str(artifacts / f"inline-player-{width}x{height}.png"))
window.resize(1180,820);wait(400)
js(window.page, '$("player-expand").click()');wait(400)
assert player.width() > window.width() - 30
js(window.page, '$("player-expand").click()');wait(400)
assert player.width() < window.width() - 100
js(page, 'player.playVideo()')
until(lambda: player.last_report.get("state") == 1)
js(window.page, '$("command-open").click();$("advanced-open").click()');wait(400)
assert not player.isVisible(), "Player must not cover settings dialog"
until(lambda: js(page, 'player.getPlayerState()') == 2)
js(window.page, '$("advanced-close").click()');wait(400)
assert player.isVisible()
assert js(page, 'player.getPlayerState()') == 2, "Closing settings must not autoplay"
window.resize(768,650);wait(250)
js(window.page, '$("inline-player").scrollIntoView({block:"nearest"})');wait(250)
js(page, 'player.playVideo()')
until(lambda: player.last_report.get("state") == 1)
js(window.page, '$("queue-jump").click()');wait(400)
assert not player.isVisible(), "Scrolling to the queue must hide the video"
until(lambda: js(page, 'player.getPlayerState()') == 2)
js(window.page, '$("inline-player").scrollIntoView({block:"nearest"})');wait(400)
assert player.isVisible()
player.timer.stop()
wait(150)  # Drain any live poll before injecting the synthetic restriction.
player.update_status('{"error":150}')
until(lambda: "ไม่อนุญาต" in js(window.page, '$("preview-status").textContent'))
player.timer.start()
js(window.page, '$("player-close").click()');wait(500)
assert not player.isVisible() and not player.timer.isActive()
assert js(page, 'typeof player') == "undefined", "Closing must destroy video and audio"
js(window.page, '$("play-preview").click()')
until(lambda: player.isVisible() and player.last_report.get("ready"))
js(window.page, '$("player-close").click()');wait(300)
assert window.bridge.queue.jobs == [] and window.bridge.worker is None
js(window.page, '''metadataUrl="https://example.com/video";renderMetadata({title:"Other site",duration:60});''')
assert js(window.page, '$("play-preview").hidden')
window.close(); wait(300)
(artifacts / "preview-playback.json").write_text(json.dumps({"video_id":"983bBbJx0Mk","start":start,"end":end,"playing":True,"seek":True,"pause":True,"isolated":True,"closed_audio":True},indent=2),encoding="utf-8")
print("PASS: live inline Soda Pop playback, sound enabled, seek, pause, expand, queue scrolling, dialogs, close/reopen, restricted-video message and isolated WebChannel")
