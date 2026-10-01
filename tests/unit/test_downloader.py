import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "src"))
from yt_dw.services.downloader import ProcessRunner, compact_metadata, download_command, parse_event, validate_url


class DownloaderTests(unittest.TestCase):
    def test_rejects_non_web_and_multiple_urls(self):
        for value in ("", "file:///C:/secret", "javascript:alert(1)", "--exec calc", "https://a.test https://b.test", "https://user:password@example.com", "http://example.com:wrong"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_url(value)

    def test_url_keeps_query_literal(self):
        value = "https://www.youtube.com/watch?v=abc&list=xyz"
        self.assertEqual(validate_url(value), value)

    def test_height_cap_applies_to_combined_fallback(self):
        with tempfile.TemporaryDirectory() as directory:
            args = download_command("https://example.com/video", directory, "mp4", "720")
        self.assertEqual(args[args.index("-f") + 1], "bv*[height<=720]+ba/b[height<=720]")
        self.assertEqual(args[-2:], ["--", "https://example.com/video"])
        self.assertIn("--ignore-config", args)
        self.assertIn("--no-playlist", args)
        self.assertIn("--no-overwrites", args)

    def test_mp3_converts_audio(self):
        with tempfile.TemporaryDirectory() as directory:
            args = download_command("https://example.com/video", directory, "mp3", "best")
        self.assertIn("-x", args)
        self.assertEqual(args[args.index("--audio-format") + 1], "mp3")

    def test_invalid_mode_is_rejected(self):
        with self.assertRaises(ValueError):
            download_command("https://example.com/video", ".", "--exec", "best")

    def test_progress_and_unicode_output_path(self):
        self.assertEqual(parse_event('__PROGRESS__{"downloaded_bytes": 12}'), ("progress", {"downloaded_bytes": 12}))
        self.assertEqual(parse_event('__FILE__"D:/ทดสอบ/คลิป.mp4"'), ("file", "D:/ทดสอบ/คลิป.mp4"))
        self.assertEqual(parse_event("__PROGRESS__malformed")[0], "log")

    def test_metadata_has_no_file_thumbnail(self):
        info = compact_metadata({"title": "ทดสอบ", "thumbnail": "file:///secret", "formats": [{"height": 720, "vcodec": "h264"}, {"height": 720, "vcodec": "h264"}, {"height": 1080, "vcodec": "none"}]})
        self.assertEqual(info["thumbnail"], "")
        self.assertEqual(info["heights"], [720])
        with self.assertRaises(ValueError):
            compact_metadata({"is_live": True})

    def test_cancellation_before_spawn(self):
        runner = ProcessRunner()
        runner.cancel()
        self.assertEqual(runner.run(["nonexistent"], lambda line: None), -1)

    def test_cancels_running_process(self):
        runner = ProcessRunner()
        timer = threading.Timer(0.4, runner.cancel)
        started = time.monotonic()
        timer.start()
        try:
            code = runner.run([sys.executable, "-u", "-c", "import time; print('started'); time.sleep(15)"], lambda line: None)
        finally:
            timer.join()
        self.assertNotEqual(code, 0)
        self.assertTrue(runner.cancelled.is_set())
        self.assertLess(time.monotonic() - started, 5)


if __name__ == "__main__":
    unittest.main()
