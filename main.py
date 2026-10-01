from __future__ import annotations

import json
import os
import sys
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QObject, QThread, Signal, Slot, QUrl, QTimer
from PySide6.QtGui import QDesktopServices, QIcon
from PySide6.QtWidgets import QApplication, QFileDialog, QMainWindow
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineSettings
from PySide6.QtWebEngineWidgets import QWebEngineView

from downloader import ROOT, RESOURCE, ProcessRunner, base_command, compact_metadata, compact_collection, collection_url, download_command, find_tool, parse_event, validate_url
from queue_model import QueueState, ACTIVE, TERMINAL


class Worker(QThread):
    event = Signal(str, object)
    outcome = Signal(object)

    def __init__(self, action, request, parent=None):
        super().__init__(parent)
        self.action = action
        self.request = request
        self.runner = ProcessRunner()
        self.job_id = request.get("job_id", "")
        self.result = None

    def run(self):
        lines, files, metadata = [], [], []
        try:
            if self.action == "analyze":
                args = base_command() + ["--dump-single-json", "--skip-download", "--", validate_url(self.request["url"])]
            elif self.action == "collection":
                args = [a for a in base_command() if a != "--no-playlist"] + ["--yes-playlist", "--flat-playlist", "--dump-single-json", "--skip-download", "--playlist-end", str(self.request["limit"]), "--", self.request["url"]]
            elif self.action == "update":
                args = [find_tool("yt-dlp"), "--ignore-config", "-U", "--socket-timeout", "20"]
            else:
                args = download_command(**self.request)

            def output(line):
                if self.action in ("analyze", "collection") and line.startswith("{"):
                    info = json.loads(line)
                    metadata.append(compact_collection(info) if self.action == "collection" else compact_metadata(info))
                    return
                kind, value = parse_event(line)
                if kind == "file":
                    files.append(value)
                elif kind == "thumbnails" and isinstance(value, list):
                    for item in value:
                        if isinstance(item, dict) and item.get("filepath"):
                            files.append(item["filepath"])
                elif kind == "log":
                    lines.append(str(value))
                    del lines[:-80]
                self.event.emit(kind, value)

            code = self.runner.run(args, output)
            if self.runner.cancelled.is_set():
                self.outcome.emit({"state": "cancelled"})
            elif code:
                errors = [line for line in lines if "ERROR:" in line]
                self.outcome.emit({"state": "error", "message": (errors[-1] if errors else "\n".join(lines[-6:])) or "อ่านข้อมูลไม่สำเร็จ ตรวจสอบลิงก์และการเชื่อมต่ออินเทอร์เน็ต"})
            elif self.action in ("analyze", "collection") and not metadata:
                self.outcome.emit({"state": "error", "message": "ไม่พบข้อมูลวิดีโอ ลองใช้ลิงก์ของคลิปโดยตรง"})
            elif self.action == "download" and not any(Path(f).is_file() for f in files):
                self.outcome.emit({"state": "error", "message": "ไม่พบไฟล์ที่ดาวน์โหลด ลิงก์อาจเป็นไลฟ์หรือไม่มีรูปแบบที่เลือก ลองอ่านข้อมูลและเลือกความละเอียดใหม่"})
            else:
                self.outcome.emit({"state": "success", "metadata": metadata[0] if metadata else None,
                                   "files": list(dict.fromkeys(f for f in files if isinstance(f, str) and Path(f).is_file()))})
        except Exception as exc:
            self.runner.cancel()
            self.outcome.emit({"state": "cancelled" if self.runner.cancelled.is_set() and not str(exc) else "error", "message": str(exc)})


from queue_bridge import Bridge
from preview_player import PreviewPlayer, APP_ID


class LocalPage(QWebEnginePage):
    def acceptNavigationRequest(self, url, navigation_type, is_main_frame):
        return url.isLocalFile() and Path(url.toLocalFile()).resolve() == (RESOURCE / "ui" / "index.html").resolve()


class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("YT-DW · Video Downloader")
        self.setWindowIcon(QIcon(str(RESOURCE / "ui" / "icon.svg")))
        self.resize(1180, 820)
        self.setMinimumSize(540, 650)
        self.view = QWebEngineView(self)
        self.page = LocalPage(self.view)
        self.view.setPage(self.page)
        settings = self.page.settings()
        settings.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.JavascriptCanOpenWindows, False)
        self.bridge = Bridge(self, Worker)
        self.channel = QWebChannel(self.page)
        self.channel.registerObject("backend", self.bridge)
        self.page.setWebChannel(self.channel)
        self.setCentralWidget(self.view)
        self.view.setUrl(QUrl.fromLocalFile(str(RESOURCE / "ui" / "index.html")))
        self.closing = False
        self.preview_player = None

    def open_preview(self, video_id, title):
        if self.preview_player is None:
            self.preview_player = PreviewPlayer(self.view, lambda data: self.bridge.emit("previewStatus", data), self.player_fullscreen)
        self.preview_player.play(video_id, title)
        self.bridge.emit("previewOpened", {})

    def player_fullscreen(self, request):
        request.accept()
        if request.toggleOn():
            self.player_was_maximized = self.isMaximized()
            self.showFullScreen()
        else:
            self.restore_player_window()
        self.bridge.emit("previewExpanded", request.toggleOn())

    def restore_player_window(self):
        if self.isFullScreen():
            self.showMaximized() if getattr(self, "player_was_maximized", False) else self.showNormal()

    def closeEvent(self, event):
        if self.preview_player:
            self.preview_player.stop_playback()
        if self.bridge.worker or self.bridge.workers:
            self.closing = True
            self.bridge.shutdown()
            event.ignore()
            QTimer.singleShot(150, self.finish_close)
        else:
            self.bridge.shutdown()
            event.accept()

    def finish_close(self):
        if self.bridge.worker or self.bridge.workers:
            QTimer.singleShot(150, self.finish_close)
        else:
            self.close()


def main():
    if os.name == "nt":
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
    app = QApplication(sys.argv)
    app.setApplicationName("YT-DW")
    app.setOrganizationName("Up-Skill")
    window = Window()
    window.show()
    if "--smoke-test" in sys.argv:
        destination = Path(sys.argv[sys.argv.index("--smoke-test") + 1])
        def inspect():
            def report(value):
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_text(str(value), encoding="utf-8")
                window.view.grab().save(str(destination.with_suffix(".png")))
                app.exit(0 if value and json.loads(value).get("connected") else 1)
            window.page.runJavaScript('JSON.stringify({connected:Boolean(backend),ready:!$("download").disabled,title:document.title,folder:$("folder").textContent,tools:$("tools-status").textContent})', report)
        QTimer.singleShot(3000, inspect)
        QTimer.singleShot(15000, lambda: app.exit(2))
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
