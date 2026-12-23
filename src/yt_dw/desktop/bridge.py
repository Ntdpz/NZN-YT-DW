from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QObject, Signal, Slot, QTimer, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QApplication, QFileDialog

from yt_dw.services.downloader import ROOT, download_command, find_tool, validate_url, collection_url, resource_key
from yt_dw.core.queue import QueueState, ACTIVE, TERMINAL
from yt_dw.desktop.player import youtube_video_id
from yt_dw.services.download_paths import resolve_download_folder
from yt_dw.resources import DATA
from yt_dw.services.platform import reveal_command
from yt_dw.services.updater import RELEASES
from yt_dw import __version__
from yt_dw.desktop.app_update import AppUpdate


class Bridge(QObject):
    message = Signal(str)

    def __init__(self, window, worker_class):
        super().__init__(window)
        self.window, self.worker_class = window, worker_class
        self.worker = None  # Metadata / collection / updater, independent of downloads.
        self.workers = {}
        self.shutting_down = False
        self.app_update = AppUpdate(self)
        self.state_path = DATA / "settings.json"
        try:
            self.settings = json.loads(self.state_path.read_text(encoding="utf-8"))
            if not isinstance(self.settings, dict):
                self.settings = {}
        except (OSError, ValueError):
            self.settings = {}
        if not isinstance(self.settings.get("history", []), list):
            self.settings["history"] = []
        self.folder, self.folder_is_default = resolve_download_folder(self.settings, ROOT)
        try:
            self.queue = QueueState(self.settings.get("jobs", []), self.settings.get("concurrency", 1 if (os.cpu_count() or 2) <= 4 else 2), self.settings.get("paused", False))
        except (ValueError, TypeError):
            self.queue = QueueState()
        self.queue_dirty = False
        self.timer = QTimer(self)
        self.timer.setInterval(500)
        self.timer.timeout.connect(self.flush_queue)
        self.timer.start()

    @Slot(str, object)
    def emit(self, kind, data):
        self.message.emit(json.dumps({"kind": kind, "data": data}, ensure_ascii=False, allow_nan=False))

    def save(self):
        self.settings.update(self.queue.snapshot(), folder=self.folder, folder_is_default=self.folder_is_default)
        try:
            self.state_path.parent.mkdir(parents=True, exist_ok=True)
            temporary = self.state_path.with_suffix(".tmp")
            temporary.write_text(json.dumps(self.settings, ensure_ascii=False, indent=2), encoding="utf-8")
            temporary.replace(self.state_path)
            return True
        except OSError as exc:
            self.emit("notice", f"บันทึกคิวไม่ได้: {exc}")
            return False

    @Slot()
    def flush_queue(self):
        if self.queue_dirty:
            self.queue_dirty = False
            self.emit("queue", self.queue.snapshot())

    def changed(self, persist=True):
        self.queue_dirty = True
        if persist:
            self.save()
        self.flush_queue()

    @Slot()
    def initialize(self):
        self.emit("init", {"folder": self.folder, "history": self.settings.get("history", [])[:100],
                          "platform": sys.platform,
                          "version": __version__, "appUpdate": self.app_update.supported,
                          "tools": {name: bool(find_tool(name)) for name in ("yt-dlp", "ffmpeg", "ffprobe", "deno")}})
        self.emit("queue", self.queue.snapshot())

    @Slot()
    def checkAppUpdate(self):
        self.app_update.check()

    @Slot()
    def applyAppUpdate(self):
        self.app_update.apply()

    @Slot()
    def uiReady(self):
        if all(find_tool(name) for name in ("yt-dlp", "ffmpeg", "ffprobe", "deno")):
            self.window.mark_update_ready()

    @Slot(str)
    def playPreview(self, payload):
        if self.shutting_down:
            return
        try:
            data = json.loads(payload)
            self.window.open_preview(youtube_video_id(data.get("url", "")), str(data.get("title", ""))[:500])
        except (ValueError, TypeError, AttributeError) as exc:
            self.emit("notice", str(exc))

    @Slot(str)
    def previewLayout(self, payload):
        try:
            if self.window.preview_player:
                self.window.preview_player.place(json.loads(payload))
        except (ValueError, TypeError, KeyError, OverflowError):
            pass

    @Slot()
    def exitPreviewFullscreen(self):
        if self.window.preview_player:
            self.window.preview_player.player_page.runJavaScript("if(document.fullscreenElement) document.exitFullscreen()")
        self.window.restore_player_window()
        self.emit("previewExpanded", False)

    @Slot()
    def stopPreview(self):
        if self.window.preview_player:
            self.window.preview_player.stop_playback()
        self.window.restore_player_window()
        self.emit("previewClosed", {})

    @Slot(str)
    def start(self, payload):
        if self.worker or self.shutting_down or self.app_update.installing:
            return
        try:
            data = json.loads(payload)
            action = data.get("action")
            if action == "download":
                self.enqueue(payload)
                return
            if action not in ("analyze", "collection", "update"):
                raise ValueError("คำสั่งไม่ถูกต้อง")
            if action == "update":
                if sys.platform == "darwin":
                    if not QDesktopServices.openUrl(QUrl(RELEASES)):
                        raise ValueError("เปิดหน้าดาวน์โหลดไม่สำเร็จ")
                    self.emit("notice", "ดาวน์โหลดรุ่นใหม่แล้วแทนที่ YT-DW ใน Applications · คิวและไฟล์ยังอยู่")
                    return
                if self.workers:
                    raise ValueError("พักคิวและรอให้งานที่กำลังดาวน์โหลดจบก่อนอัปเดต")
                request = {}
            else:
                request = {"url": validate_url(data.get("url", ""))}
            if action == "collection":
                limit = int(data.get("limit", 100))
                if not 1 <= limit <= 500:
                    raise ValueError("อ่านรายการได้ครั้งละ 1–500 คลิป")
                request.update(url=collection_url(request["url"], data.get("channel_tab", "videos")), limit=limit)
            self.worker = self.worker_class(action, request, self)
            self.worker.event.connect(self.utility_event)
            self.worker.outcome.connect(self.store_outcome)
            self.worker.finished.connect(self.utility_finished)
            self.emit("started", {"action": action, "url": request.get("url", "")})
            self.worker.start()
        except Exception as exc:
            self.emit("result", {"action": "validation", "state": "error", "message": str(exc)})

    @Slot(str, object)
    def utility_event(self, kind, value):
        if kind == "log":
            self.emit("log", value)

    @Slot(object)
    def store_outcome(self, result):
        worker = self.sender()
        worker.result = result

    @Slot()
    def utility_finished(self):
        worker = self.sender()
        result = worker.result or {"state": "error", "message": "งานหยุดโดยไม่มีผลลัพธ์"}
        result.update(action=worker.action, url=worker.request.get("url", ""), limit=worker.request.get("limit"))
        self.worker = None
        worker.deleteLater()
        self.emit("result", result)
        self.schedule()

    @Slot(str)
    def enqueue(self, payload):
        if self.shutting_down or self.app_update.installing:
            return
        try:
            data = json.loads(payload)
            entries = data.get("entries") or [{"url": url} for url in data.get("urls", [data.get("url", "")])]
            if not isinstance(entries, list) or not 1 <= len(entries) <= 500:
                raise ValueError("เพิ่มได้ครั้งละ 1–500 ลิงก์")
            requests = []
            for entry in entries:
                request = {"url": validate_url(entry.get("url", "")), "folder": self.folder,
                           "mode": data.get("mode", "mp4"), "quality": data.get("quality", "best"),
                           "start": data.get("start", ""), "end": data.get("end", ""),
                           "thumbnail": bool(data.get("thumbnail", False)), "embed": data.get("embed", False) is True, "language": data.get("language", ""), "track": data.get("track", "")}
                download_command(**request)  # Validate every request before mutating the queue.
                requests.append((request, str(entry.get("title") or request["url"])[:500]))
            pending_signatures = {self.queue.signature(j["request"]) for j in self.queue.jobs if j["state"] not in TERMINAL}
            count = len({self.queue.signature(r) for r, title in requests} - pending_signatures)
            if len(self.queue.jobs) + count > 500:
                raise ValueError("คิวเก็บได้สูงสุด 500 งาน ล้างงานที่เสร็จแล้วก่อน")
            added = self.queue.add(requests)
            self.changed()
            self.emit("enqueued", {"count": len(added), "duplicates": len(entries) - len(added)})
            self.schedule()
        except Exception as exc:
            self.emit("notice", str(exc))

    def schedule(self):
        if self.shutting_down or self.app_update.installing or (self.worker and self.worker.action == "update"):
            return
        for job in self.queue.eligible():
            worker = self.worker_class("download", job["request"], self)
            self.workers[job["id"]] = worker
            job.update(state="running", error="", speed=None, eta=None)
            worker.event.connect(self.job_event)
            worker.outcome.connect(self.store_outcome)
            worker.finished.connect(self.job_finished)
            worker.start()
        self.changed()

    @Slot(str, object)
    def job_event(self, kind, value):
        worker = self.sender()
        job = self.queue.get(worker.job_id)
        if not job:
            return
        if kind == "progress" and isinstance(value, dict):
            total = value.get("total_bytes") or value.get("total_bytes_estimate")
            job.update(progress=min(100, max(0, (value.get("downloaded_bytes") or 0) / total * 100)) if total else 0,
                       speed=value.get("speed"), eta=value.get("eta"))
            if job["state"] != "cancelling":
                job["state"] = "running"
        elif kind == "postprocess" and job["state"] != "cancelling":
            job.update(state="processing", speed=None, eta=None)
        elif kind == "log":
            job["logs"].append(str(value))
            del job["logs"][:-40]
        self.queue_dirty = True

    @Slot()
    def job_finished(self):
        worker = self.sender()
        job = self.queue.get(worker.job_id)
        result = worker.result or {"state": "error", "message": "งานหยุดโดยไม่มีผลลัพธ์"}
        self.workers.pop(worker.job_id, None)
        if job:
            state = "queued" if self.shutting_down and result["state"] == "cancelled" else result["state"]
            job.update(state=state, files=result.get("files", []), error=result.get("message", ""),
                       progress=100 if state == "success" else 0, speed=None, eta=None)
            if state == "success":
                history = self.settings.get("history", [])
                for path in job["files"]:
                    history = [entry for entry in history if entry.get("path") != path]
                    history.insert(0, {"path": path, "name": Path(path).name,
                                       "mode": Path(path).suffix.lstrip("."), "date": datetime.now().astimezone().isoformat(timespec="seconds")})
                self.settings["history"] = history[:100]
                self.emit("history", self.settings["history"])
            self.emit("job-result", {"id": job["id"], "state": state, "files": job["files"], "message": job["error"]})
        worker.deleteLater()
        self.changed()
        self.schedule()

    @Slot(str)
    def queueControl(self, payload):
        if self.shutting_down or self.app_update.installing:
            return
        try:
            data = json.loads(payload)
            action, identifier = data.get("action"), data.get("id")
            job = self.queue.get(identifier)
            if action == "pause":
                self.queue.paused = True
            elif action == "resume":
                self.queue.paused = False
            elif action == "concurrency":
                value = int(data.get("value"))
                if not 1 <= value <= 4:
                    raise ValueError("เลือกจำนวนงานพร้อมกันระหว่าง 1–4")
                self.queue.concurrency = value
            elif action in ("cancel", "stop-all"):
                targets = self.queue.jobs if action == "stop-all" else ([job] if job else [])
                if action == "stop-all":
                    self.queue.paused = True
                for item in targets:
                    if item["state"] == "queued":
                        item["state"] = "cancelled"
                    elif item["id"] in self.workers:
                        item["state"] = "cancelling"
                        self.workers[item["id"]].runner.cancel()
            elif action in ("retry", "retry-all"):
                for item in self.queue.jobs if action == "retry-all" else ([job] if job else []):
                    if item["state"] in ("error", "cancelled"):
                        signature = self.queue.signature(item["request"])
                        if any(j is not item and j["state"] not in TERMINAL and self.queue.signature(j["request"]) == signature for j in self.queue.jobs):
                            continue
                        item.update(state="queued", progress=0, error="", logs=[], files=[])
            elif action in ("up", "down"):
                self.queue.move(identifier, action)
            elif action == "clear":
                self.queue.jobs = [j for j in self.queue.jobs if j["state"] not in TERMINAL]
            elif action == "remove" and job and job["state"] not in ACTIVE:
                self.queue.jobs.remove(job)
            else:
                raise ValueError("คำสั่งคิวไม่ถูกต้อง")
            self.changed()
            self.schedule()
        except Exception as exc:
            self.emit("notice", str(exc))

    @Slot()
    def cancel(self):
        if self.worker:
            self.emit("cancelling", {})
            self.worker.runner.cancel()

    def shutdown(self):
        self.shutting_down = True
        if self.workers or any(j["state"] == "queued" for j in self.queue.jobs):
            self.queue.paused = True
        if self.worker:
            self.worker.runner.cancel()
        for worker in self.workers.values():
            worker.runner.cancel()
        self.save()

    @Slot()
    def chooseFolder(self):
        selected = QFileDialog.getExistingDirectory(self.window, "เลือกโฟลเดอร์สำหรับงานใหม่", self.folder)
        if selected:
            self.folder = selected
            self.folder_is_default = False
            self.save()
            self.emit("folder", selected)

    @Slot()
    def paste(self):
        self.emit("clipboard", QApplication.clipboard().text())

    @Slot()
    def openFolder(self):
        try:
            Path(self.folder).mkdir(parents=True, exist_ok=True)
            QDesktopServices.openUrl(QUrl.fromLocalFile(self.folder))
        except OSError as exc:
            self.emit("notice", str(exc))

    @Slot(str)
    def revealFile(self, value):
        allowed = {entry.get("path") for entry in self.settings.get("history", [])}
        allowed.update(path for job in self.queue.jobs for path in job.get("files", []))
        if value not in allowed:
            return
        path = Path(value)
        if not path.is_file():
            self.emit("notice", "ไม่พบไฟล์นี้ อาจถูกย้ายหรือลบไปแล้ว")
            return
        try:
            command = reveal_command(path)
            if command:
                subprocess.Popen(command)
            else:
                QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.parent)))
        except OSError as exc:
            self.emit("notice", str(exc))
