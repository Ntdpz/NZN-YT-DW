"""Qt orchestration. Only the local WebChannel may request an app update."""
import ctypes
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import uuid

from PySide6.QtCore import QObject, QThread, QTimer, Signal, Slot

from yt_dw import __version__
from yt_dw.resources import FROZEN, RESOURCE
from yt_dw.services.app_update import (HELPER, MANAGED, STAGE, install_mode, release_for,
                                       stage_release)
from yt_dw.services.platform import terminate_tree
from yt_dw.services.updater import release_fetcher


class UpdateWork(QThread):
    progress = Signal(int)

    def __init__(self, operation, parent):
        super().__init__(parent)
        self.operation = operation
        self.result = self.error = None

    def run(self):
        try:
            self.result = self.operation(self.progress.emit)
        except Exception as exc:
            self.error = str(exc)


class AppUpdate(QObject):
    def __init__(self, bridge):
        super().__init__(bridge)
        self.bridge = bridge
        self.executable = Path(sys.executable).resolve()
        self.helper = RESOURCE / HELPER
        self.work = self.release = self.mode = None
        self.installing = False

    @property
    def supported(self):
        return sys.platform == "win32" and FROZEN and self.helper.is_file()

    def tell(self, state, **data):
        self.bridge.emit("appUpdate", {"state": state, **data})

    def check(self):
        if not self.supported or self.work or self.installing or self.bridge.shutting_down:
            return
        self.release = None
        self.tell("checking")

        def operation(_):
            mode = install_mode(self.executable, RESOURCE.resolve())
            with release_fetcher() as fetch:
                return mode, release_for(__version__, mode, fetch)

        self.start(operation, self.checked)

    def start(self, operation, finished):
        self.work = UpdateWork(operation, self)
        self.work.finished.connect(finished)
        self.work.start()

    def outcome(self):
        work, self.work = self.work, None
        work.deleteLater()
        return work.result, work.error

    @Slot()
    def checked(self):
        result, error = self.outcome()
        if error:
            self.tell("check-error", message=error)
            return
        self.mode, self.release = result
        if self.release:
            self.tell("available", current=__version__, version=self.release.version, asset=self.release.asset)
        else:
            self.tell("current")

    def apply(self):
        if not self.supported or self.work or not self.release or self.installing or self.bridge.shutting_down:
            return
        if self.bridge.worker or self.bridge.workers:
            self.tell("apply-error", message="รอให้งานที่กำลังทำอยู่เสร็จก่อนอัปเดต")
            return
        root = self.executable.parent
        folders = [self.bridge.folder, *(job["request"].get("folder") for job in self.bridge.queue.jobs)]
        try:
            for folder in filter(None, folders):
                destination = Path(folder).resolve()
                if any(destination.is_relative_to(root / name) for name in (*MANAGED[1:], STAGE)):
                    raise ValueError("ย้ายตำแหน่งดาวน์โหลดออกจากโฟลเดอร์ไฟล์แอปก่อนอัปเดต")
        except (OSError, ValueError) as exc:
            self.tell("apply-error", message=str(exc))
            return
        if not self.bridge.save():
            self.tell("apply-error", message="บันทึกคิวไม่ได้ กรุณาตรวจสอบสิทธิ์เขียนไฟล์แล้วลองใหม่")
            return
        release = self.release
        self.installing = True
        self.tell("downloading")
        self.work = UpdateWork(lambda progress: stage_release(self.executable, self.helper, release, progress), self)
        self.work.progress.connect(self.progress)
        self.work.finished.connect(self.staged)
        self.work.start()

    @Slot(int)
    def progress(self, percent):
        self.tell("progress", percent=percent)

    @Slot()
    def staged(self):
        stage, error = self.outcome()
        if stage:
            try:
                if not self.bridge.save():
                    raise OSError("บันทึกคิวก่อนเปิดแอปใหม่ไม่ได้")
                token = uuid.uuid4().hex
                (stage / "handoff").write_text(token, encoding="ascii")
                pid = os.getppid() if self.mode == "single" else os.getpid()
                # The separately frozen helper must load its own DLLs and Python runtime.
                ctypes.windll.kernel32.SetDllDirectoryW(None)
                try:
                    process = subprocess.Popen([str(stage / HELPER), self.mode, self.executable.name, str(pid), token,
                                                self.release.version, self.release.sha256], cwd=stage,
                                               env={**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"})
                finally:
                    ctypes.windll.kernel32.SetDllDirectoryW(str(RESOURCE))
            except OSError as exc:
                shutil.rmtree(stage, ignore_errors=True)
                error = str(exc)
            else:
                self.wait_for_helper(stage, process, time.monotonic() + 30)
                return
        self.installing = False
        self.tell("apply-error", message=error)

    def wait_for_helper(self, stage, process, deadline):
        if process.poll() is None and time.monotonic() < deadline:
            if (stage / "helper-ready").is_file():
                self.installing = False
                self.bridge.window.close()
            else:
                QTimer.singleShot(150, lambda: self.wait_for_helper(stage, process, deadline))
            return
        if process.poll() is None:
            try:
                terminate_tree(process)
            except (OSError, subprocess.SubprocessError):
                pass
        # A helper that did not acknowledge the handoff never gets a verified go-ahead.
        detail = "เริ่มตัวช่วยอัปเดตไม่สำเร็จ"
        try:
            (stage / "handoff").unlink(missing_ok=True)
            (stage / "finished").touch()
        except OSError as exc:
            detail += f" · {exc}"
        self.installing = False
        self.tell("apply-error", message=detail)
