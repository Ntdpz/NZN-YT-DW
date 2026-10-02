from __future__ import annotations
import json
from pathlib import Path
import sys
from PySide6.QtCore import QThread, Signal
from yt_dw.services.downloader import ProcessRunner, base_command, compact_metadata, compact_collection, download_command, updatable_tool, parse_event, validate_url
from yt_dw.services.updater import update_windows_tool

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
                if sys.platform != "win32":
                    raise ValueError("อัปเดตทั้งแอปจากหน้าดาวน์โหลด YT-DW")
                update_windows_tool(updatable_tool("yt-dlp"), self.runner.cancelled,
                                    lambda line: self.event.emit("log", line))
                self.outcome.emit({"state": "success"})
                return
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
            was_cancelled = self.runner.cancelled.is_set()
            self.runner.cancel()
            self.outcome.emit({"state": "cancelled" if was_cancelled else "error", "message": str(exc)})
