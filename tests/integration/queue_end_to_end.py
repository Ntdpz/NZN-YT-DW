"""Real queue through QWebChannel: parallel workers, pause, cancel, retry, restore."""
import functools
import http.server
import json
import os
import shutil
import sys
import tempfile
import threading
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--disable-gpu")
os.environ.setdefault("QT_QUICK_BACKEND", "software")
PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "src"))
from yt_dw.services import network
network.PUBLIC_POLICY = network.NetworkPolicy(test_loopback=True)
from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtWidgets import QApplication
from yt_dw.app import Window
from yt_dw.core.queue import QueueState


class SlowHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass
    def copyfile(self, source, output):
        try:
            while chunk := source.read(8192):
                output.write(chunk)
                output.flush()
                time.sleep(.03)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass


def main():
    artifacts = PROJECT_ROOT / "build" / "test-results"
    with tempfile.TemporaryDirectory(prefix="ytdw-queue-") as directory:
        root = Path(directory)
        sys.path.insert(0, str(PROJECT_ROOT / "scripts" / "dev"))
        from media_fixture import sample_video
        sample = sample_video()
        for name in ("a.mp4", "b.mp4", "c.mp4"):
            shutil.copyfile(sample, root / name)
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(SlowHandler, directory=str(root)))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        origin = f"http://127.0.0.1:{server.server_port}"
        (root / "list.html").write_text(f'<html><head><title>Queue collection</title></head><body><video controls src="{origin}/a.mp4"></video><video controls src="{origin}/b.mp4"></video></body></html>', encoding="utf-8")
        app = QApplication([])
        window = Window()
        window.bridge.queue = QueueState()
        window.bridge.folder = str(root / "output")
        window.bridge.state_path = root / "settings.json"
        window.bridge.settings = {}
        window.resize(1280, 900)
        window.show()
        def wait(ms):
            loop = QEventLoop(); QTimer.singleShot(ms, loop.quit); loop.exec()
        def js(source):
            result = []; loop = QEventLoop()
            window.page.runJavaScript(source, lambda value: (result.append(value), loop.quit()))
            QTimer.singleShot(5000, loop.quit); loop.exec()
            assert result, "JavaScript timeout"
            return result[0]
        def until(predicate, timeout=60000):
            for _ in range(timeout // 100):
                if predicate():
                    return
                wait(100)
            raise AssertionError("Queue timeout: " + str(window.bridge.queue.snapshot()))
        def command(action, identifier="", value=None):
            js("control(" + json.dumps(action) + "," + json.dumps(identifier) + "," + json.dumps(value) + ")")
            wait(100)
        try:
            wait(1800)
            assert js("Boolean(backend)")
            command("pause")
            js('$("url").value=' + json.dumps("\n".join(origin + "/" + n for n in ("a.mp4", "b.mp4", "c.mp4"))) + ';setStep(1);$("next-step").click();$("next-step").click();$("download").click()')
            assert js('$("paused-download").open') is True
            assert not window.bridge.queue.jobs, "Paused choice must not enqueue before the user decides"
            js('$("paused-download-add").click()')
            until(lambda: len(window.bridge.queue.jobs) == 3)
            assert len(window.bridge.workers) == 0
            assert js('document.querySelectorAll(".queue-job").length') == 3
            third = window.bridge.queue.jobs[2]["id"]
            command("up", third)
            assert window.bridge.queue.jobs[1]["id"] == third
            command("resume")
            until(lambda: len(window.bridge.workers) == 2)
            command("pause")
            window.view.grab().save(str(artifacts / "ui-v2-parallel.png"))
            assert js('$("download").disabled') is False, "Adding jobs while running must remain possible"
            until(lambda: not window.bridge.workers)
            assert [j["state"] for j in window.bridge.queue.jobs] == ["success", "success", "queued"]
            last = window.bridge.queue.jobs[-1]
            command("resume")
            until(lambda: last["state"] in ("running", "processing"))
            command("cancel", last["id"])
            until(lambda: not window.bridge.workers)
            assert last["state"] == "cancelled"
            command("retry", last["id"])
            until(lambda: all(j["state"] == "success" for j in window.bridge.queue.jobs))
            assert len(window.bridge.settings["history"]) == 3
            assert all(Path(j["files"][0]).is_file() for j in window.bridge.queue.jobs)
            wait(300)
            assert js('document.querySelectorAll(".queue-job[data-state=success]").length') == 3
            window.view.grab().save(str(artifacts / "ui-v2-success.png"))
            print("PASS real queue: two parallel downloads, pause without cancelling, pending reorder, cancel, retry, history, unlocked add", flush=True)
            # Collection reader uses a real generic HTML5 playlist through yt-dlp.
            js('$("url").value=' + json.dumps(origin + "/list.html") + ';$("command-open").click();$("browse").click()')
            until(lambda: window.bridge.worker is None and bool(js("collectionEntries.length")))
            assert js("collectionEntries.length") == 2
            js('$("collection-all").click()')
            assert js('$("collection-add").disabled') is False
            wait(350)  # Let Qt compose the newly populated dialog before capturing it.
            window.view.grab().save(str(artifacts / "ui-v2-collection.png"))
            command("pause")
            js('$("collection-add").click()')
            assert js('$("paused-download").open') is True
            js('$("paused-download-add").click()')
            until(lambda: len(window.bridge.queue.jobs) == 5)
            saved = json.loads(window.bridge.state_path.read_text(encoding="utf-8"))
            restored = QueueState(saved["jobs"], saved["concurrency"], saved["paused"])
            assert restored.paused and len(restored.jobs) == 5
            assert len(restored.eligible()) == 0
            print("PASS real collection: read two clips, select all, enqueue selection, persist and restore paused", flush=True)
            command("stop-all")
            assert all(j["state"] in ("success", "cancelled") for j in window.bridge.queue.jobs)
            command("clear")
            assert not window.bridge.queue.jobs
            print("PASS stop all, clear terminal jobs", flush=True)
            # Closing during real downloads cancels workers but persists resumable queued jobs.
            window.bridge.folder = str(root / "recovery")
            command("resume")
            js('$("url").value=' + json.dumps("\n".join(origin + "/" + n for n in ("a.mp4", "b.mp4", "c.mp4"))) + ';setStep(1);$("next-step").click();$("next-step").click();$("download").click()')
            until(lambda: len(window.bridge.workers) == 2)
            window.close()
            until(lambda: not window.bridge.workers)
            saved = json.loads(window.bridge.state_path.read_text(encoding="utf-8"))
            restored = QueueState(saved["jobs"], saved["concurrency"], saved["paused"])
            assert restored.paused and len(restored.jobs) == 3
            assert all(j["state"] == "queued" for j in restored.jobs)
            print("PASS graceful close during two downloads: all unfinished jobs restored queued and paused", flush=True)
        finally:
            window.close()
            while window.bridge.worker or window.bridge.workers:
                wait(100)
            server.shutdown(); server.server_close()


if __name__ == "__main__":
    main()
