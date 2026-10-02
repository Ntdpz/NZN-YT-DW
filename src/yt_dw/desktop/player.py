"""Isolated YouTube player: remote frames never receive the download WebChannel."""
from __future__ import annotations

import json
import re

from PySide6.QtCore import QTimer, QUrl, QRect
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineSettings, QWebEngineProfile
from PySide6.QtWebEngineWidgets import QWebEngineView

from yt_dw.services.downloader import RESOURCE, resource_key, validate_url
from yt_dw.desktop.network import protect_profile

APP_ID = "UpSkill.YT-DW"
PLAYER_ORIGIN = "https://upskill.yt-dw/"


def youtube_video_id(url):
    key = resource_key(validate_url(url))
    if not key.startswith("youtube:") or not re.fullmatch(r"[A-Za-z0-9_-]{11}", key[8:]):
        raise ValueError("เครื่องเล่นรองรับลิงก์คลิป YouTube เช่น watch, Shorts หรือ youtu.be")
    return key[8:]


class PlayerPage(QWebEnginePage):
    loading_local_document = False

    def acceptNavigationRequest(self, url, navigation_type, is_main_frame):
        # No top-level navigation, popups or access to the privileged local UI.
        if is_main_frame:
            if self.loading_local_document and url.scheme() == "data":
                self.loading_local_document = False
                return True
            return url.toString() in (PLAYER_ORIGIN, "about:blank")
        host = url.host().lower()
        return url.scheme() == "https" and (host == "youtube.com" or host.endswith(".youtube.com") or host == "youtube-nocookie.com" or host.endswith(".youtube-nocookie.com"))


class PreviewPlayer(QWebEngineView):
    def __init__(self, parent, report_callback, fullscreen_callback):
        super().__init__(parent)
        self.report_callback = report_callback
        self.profile = QWebEngineProfile(self)
        self.interceptor = protect_profile(self.profile)
        self.player_page = PlayerPage(self.profile, self)
        self.player_page.permissionRequested.connect(lambda permission: permission.deny())
        self.setPage(self.player_page)
        settings = self.player_page.settings()
        settings.setAttribute(QWebEngineSettings.WebAttribute.JavascriptCanOpenWindows, False)
        settings.setAttribute(QWebEngineSettings.WebAttribute.FullScreenSupportEnabled, True)
        self.player_page.fullScreenRequested.connect(fullscreen_callback)
        self.timer = QTimer(self)
        self.timer.setInterval(500)
        self.timer.timeout.connect(self.poll)
        self.video_id = ""
        self.last_report = {}
        self.hide()

    def play(self, video_id, title):
        self.video_id = video_id
        self.last_report = {}
        template = (RESOURCE / "ui" / "player.html").read_text(encoding="utf-8")
        html = template.replace("__VIDEO_ID__", json.dumps(video_id)).replace("__ORIGIN__", json.dumps(PLAYER_ORIGIN.rstrip("/")))
        html = html.replace("__TOKENS__", (RESOURCE / "tokens.css").read_text(encoding="utf-8"))
        # A base URL identifies this desktop app in YouTube's HTTP Referer.
        self.player_page.loading_local_document = True
        self.setHtml(html, QUrl(PLAYER_ORIGIN))
        self.timer.start()

    def poll(self):
        if not self.isVisible():
            return
        self.player_page.runJavaScript("JSON.stringify(window.playerReport || {})", self.update_status)

    def update_status(self, value):
        if not self.isVisible():
            return
        try:
            report = json.loads(value or "{}")
        except (ValueError, TypeError):
            return
        self.last_report = report
        error = report.get("error")
        if error:
            messages = {100: "คลิปถูกลบ เป็นส่วนตัว หรือไม่พบคลิป", 101: "เจ้าของคลิปไม่อนุญาตให้เล่นในโปรแกรม", 150: "เจ้าของคลิปไม่อนุญาตให้เล่นในโปรแกรม", 153: "YouTube ไม่สามารถยืนยันเครื่องเล่นนี้ได้", 5: "เครื่องเล่นไม่รองรับวิดีโอนี้"}
            text = messages.get(error, "เล่นคลิปนี้ไม่สำเร็จ")
        elif report.get("ready"):
            text = {1: "กำลังเล่น", 2: "หยุดชั่วคราว", 0: "เล่นจบแล้ว", 3: "กำลังโหลดวิดีโอ…"}.get(report.get("state"), "กด ▶ เพื่อเล่นวิดีโอ")
        elif report.get("timeout"):
            text = "เปิดเครื่องเล่นนานกว่าปกติ · ตรวจสอบอินเทอร์เน็ต"
        else:
            text = "กำลังเปิดเครื่องเล่น…"
        self.report_callback({"text": text, "error": bool(error)})

    def place(self, data):
        visible = bool(data.get("visible")) and self.timer.isActive()
        if not visible:
            if self.isVisible():
                self.player_page.runJavaScript("if(window.player) player.pauseVideo()")
            self.hide()
            return
        scale = self.parentWidget().width() / max(1, float(data.get("viewport", 1)))
        rect = QRect(*(round(float(data[k]) * scale) for k in ("x", "y", "width", "height")))
        rect = rect.intersected(self.parentWidget().rect())
        if rect.width() < 200 or rect.height() < 200:
            self.hide()
            return
        self.setGeometry(rect)
        self.show()
        self.raise_()

    def stop_playback(self):
        self.timer.stop()
        self.stop()
        self.setUrl(QUrl("about:blank"))
        self.last_report = {}
        self.hide()
