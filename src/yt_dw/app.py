from __future__ import annotations

import json
import os
import sys
import subprocess
import time
import hashlib
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QObject, QThread, Signal, Slot, QUrl, QTimer
from PySide6.QtGui import QDesktopServices, QIcon, QAction, QKeySequence
from PySide6.QtWidgets import QApplication, QFileDialog, QMainWindow
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineSettings, QWebEngineProfile
from PySide6.QtWebEngineWidgets import QWebEngineView

from yt_dw.services.downloader import ROOT, RESOURCE, FLAGS, ProcessRunner, base_command, compact_metadata, compact_collection, collection_url, download_command, find_tool, updatable_tool, parse_event, validate_url
from yt_dw.core.queue import QueueState, ACTIVE, TERMINAL


from yt_dw.services.worker import Worker

from yt_dw.desktop.bridge import Bridge
from yt_dw.desktop.player import PreviewPlayer, APP_ID
from yt_dw.desktop.network import protect_profile
from yt_dw import __version__
from yt_dw.resources import DATA, FROZEN
from yt_dw.services.app_update import STAGE, TOKEN, cleanup_finished, install_mode, is_link


class LocalPage(QWebEnginePage):
    def acceptNavigationRequest(self, url, navigation_type, is_main_frame):
        return url.isLocalFile() and Path(url.toLocalFile()).resolve() == (RESOURCE / "ui" / "index.html").resolve()


class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("NZN-YT-DW")
        self.setWindowIcon(QIcon(str(RESOURCE / "ui" / "icon.svg")))
        self.resize(1180, 820)
        self.setMinimumSize(540, 650)
        self.view = QWebEngineView(self)
        self.profile = QWebEngineProfile(self.view)
        self.interceptor = protect_profile(self.profile)
        self.page = LocalPage(self.profile, self.view)
        self.page.permissionRequested.connect(lambda permission: permission.deny())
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
        self.update_ready = None
        if sys.platform == "darwin":
            app_menu = self.menuBar().addMenu("NZN-YT-DW")
            quit_action = QAction("ออกจาก NZN-YT-DW", self)
            quit_action.setShortcut(QKeySequence.StandardKey.Quit)
            quit_action.setMenuRole(QAction.MenuRole.QuitRole)
            quit_action.triggered.connect(self.close)
            app_menu.addAction(quit_action)
            edit_menu = self.menuBar().addMenu("แก้ไข")
            for text, key, action in (("คัดลอก", QKeySequence.StandardKey.Copy, QWebEnginePage.WebAction.Copy),
                                      ("ตัด", QKeySequence.StandardKey.Cut, QWebEnginePage.WebAction.Cut),
                                      ("วาง", QKeySequence.StandardKey.Paste, QWebEnginePage.WebAction.Paste),
                                      ("เลือกทั้งหมด", QKeySequence.StandardKey.SelectAll, QWebEnginePage.WebAction.SelectAll)):
                item = QAction(text, self)
                item.setShortcut(key)
                item.triggered.connect(lambda checked=False, selected=action: self.page.triggerAction(selected))
                edit_menu.addAction(item)
            close_action = QAction("ปิดหน้าต่าง", self)
            close_action.setShortcut(QKeySequence.StandardKey.Close)
            close_action.triggered.connect(self.close)
            self.addAction(close_action)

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
        if self.bridge.app_update.work or self.bridge.app_update.installing:
            event.ignore()
            return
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

    def mark_update_ready(self):
        if self.update_ready:
            self.update_ready.write_bytes(__version__.encode("ascii"))
            self.update_ready = None


def windows_update_startup():
    import ctypes
    from ctypes import wintypes

    # Keep one writer per installation directory (including renamed single-file builds).
    key = hashlib.sha256(os.path.normcase(str(ROOT.resolve())).encode("utf-8")).hexdigest()
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateMutexW.argtypes = (ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR)
    kernel.CreateMutexW.restype = wintypes.HANDLE
    if not kernel.CreateMutexW(None, False, "Local\\YT-DW-" + key):
        raise ctypes.WinError(ctypes.get_last_error())
    if ctypes.get_last_error() == 183:
        raise RuntimeError("NZN-YT-DW เปิดใช้งานอยู่แล้วในโฟลเดอร์นี้")
    stage = ROOT / STAGE
    if is_link(stage):
        raise ValueError("ตำแหน่งอัปเดตไม่ถูกต้อง")
    handoff = stage / "handoff"
    if handoff.is_file() and not (stage / "finished").is_file():
        token = handoff.read_text(encoding="ascii")
        if not TOKEN.fullmatch(token) or sys.argv[1:] != ["--update-health", token]:
            raise RuntimeError(f"กำลังอัปเดต NZN-YT-DW · หากอัปเดตหยุดกลางทาง ให้ตรวจสอบ {stage}")
        return stage / (token + ".ready")
    return None


def main():
    started = time.monotonic()
    if os.name == "nt":
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
    update_ready = None
    packaged_windows = os.name == "nt" and FROZEN
    if packaged_windows:
        try:
            update_ready = windows_update_startup()
        except (OSError, RuntimeError, ValueError) as exc:
            ctypes.windll.user32.MessageBoxW(None, str(exc), "NZN-YT-DW", 0x10)
            return 1
    app = QApplication(sys.argv)
    app.setApplicationName("NZN-YT-DW")
    app.setApplicationVersion(__version__)
    app.setOrganizationName("Up-Skill")
    window = Window()
    window.update_ready = update_ready
    window.show()
    if packaged_windows:
        timer = QTimer(window)
        timer.setInterval(2000)
        timer.timeout.connect(lambda: cleanup_finished(ROOT / STAGE))
        timer.start()
    if "--smoke-test" in sys.argv:
        destination = Path(sys.argv[sys.argv.index("--smoke-test") + 1])
        def inspect():
            def report(value):
                result = json.loads(value or "{}")
                if not result.get("connected") or not result.get("ready"):
                    QTimer.singleShot(100, inspect)
                    return
                result["ui_ready_seconds"] = time.monotonic() - started
                result["tool_checks"] = {}
                for name in ("yt-dlp", "ffmpeg", "ffprobe", "deno"):
                    try:
                        check = subprocess.run([find_tool(name), "-version" if name in ("ffmpeg", "ffprobe") else "--version"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30, creationflags=FLAGS)
                        result["tool_checks"][name] = {"exit_code": check.returncode, "version": check.stdout.splitlines()[0] if check.stdout else ""}
                    except Exception as exc:
                        result["tool_checks"][name] = {"exit_code": -1, "error": str(exc)}
                result["data_root"] = str(ROOT)  # Existing Windows release receipt contract.
                result["state_directory"] = str(DATA)
                result["resource_root"] = str(RESOURCE)
                result["download_folder"] = window.bridge.folder
                if packaged_windows:
                    result["update_mode"] = install_mode(Path(sys.executable).resolve(), RESOURCE.resolve())
                    result["update_helper"] = window.bridge.app_update.supported
                if "--smoke-local-media" in sys.argv:
                    try:
                        source = Path(sys.argv[sys.argv.index("--smoke-local-media") + 1]).resolve(strict=True)
                        output = destination.parent / (destination.stem + "-cut.mp3")
                        if output.exists():
                            raise ValueError("Smoke output already exists; preserve it")
                        subprocess.run([find_tool("ffmpeg"), "-v", "error", "-protocol_whitelist", "file", "-i", str(source),
                                        "-ss", "1", "-t", "2", "-vn", "-c:a", "libmp3lame", str(output)],
                                       capture_output=True, check=True, timeout=60, creationflags=FLAGS)
                        probe = subprocess.run([find_tool("ffprobe"), "-v", "error", "-show_entries", "format=duration:stream=codec_name", "-of", "json", str(output)], capture_output=True, timeout=30, creationflags=FLAGS, check=True)
                        result["download_check"] = json.loads(probe.stdout)
                        result["local_media_output"] = str(output)
                    except Exception as exc:
                        result["download_error"] = str(exc)
                if "--smoke-media" in sys.argv:
                    try:
                        media_url = sys.argv[sys.argv.index("--smoke-media") + 1]
                        lines = []
                        output = destination.parent / "smoke-downloads" if sys.platform == "darwin" else ROOT / "Downloads"
                        command = download_command(media_url, str(output), "mp3", "best", start="00:00:01", end="00:00:03")
                        code = ProcessRunner().run(command, lines.append)
                        files = [event[1] for line in lines if (event := parse_event(line))[0] == "file"]
                        if code or not files:
                            raise RuntimeError("Smoke download failed: " + "\n".join(lines[-6:]))
                        probe = subprocess.run([find_tool("ffprobe"), "-v", "error", "-show_entries", "format=duration:stream=codec_name", "-of", "json", files[-1]], capture_output=True, timeout=30, creationflags=FLAGS, check=True)
                        result["download_check"] = json.loads(probe.stdout)
                    except Exception as exc:
                        result["download_error"] = str(exc)
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
                window.view.grab().save(str(destination.with_suffix(".png")))
                app.exit(0 if result.get("connected") and result.get("ready") and not result.get("download_error") and all(check["exit_code"] == 0 for check in result["tool_checks"].values()) else 1)
            window.page.runJavaScript('JSON.stringify({connected:Boolean(backend),ready:!$("download").disabled,title:document.title,folder:$("folder").textContent,tools:$("tools-status").textContent,version:$("app-version").textContent})', report)
        window.page.loadFinished.connect(lambda ok: QTimer.singleShot(100, inspect) if ok else app.exit(1))
        QTimer.singleShot(15000, lambda: app.exit(2))
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
