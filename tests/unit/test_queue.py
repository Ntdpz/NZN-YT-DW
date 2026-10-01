import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "src"))
from yt_dw.services.downloader import timestamp, collection_url, compact_collection, compact_metadata, download_command
from yt_dw.core.queue import QueueState


def request(url="https://www.youtube.com/watch?v=one", mode="mp4"):
    return {"url": url, "folder": ".", "mode": mode, "quality": "best"}


class QueueTests(unittest.TestCase):
    def test_concurrency_and_same_video_alias_serialization(self):
        q = QueueState(concurrency=3)
        q.add([(request(), "one"), (request("https://youtu.be/one", "mp3"), "same"), (request("https://example.com/two"), "two"), (request("https://example.com/three"), "three")])
        self.assertEqual([j["title"] for j in q.eligible()], ["one", "two", "three"])
        for j in q.eligible():
            j["state"] = "running"
        self.assertEqual(q.eligible(), [])
        q.jobs[0]["state"] = "success"
        self.assertEqual(q.eligible()[0]["title"], "same")

    def test_duplicates_and_pausing(self):
        q = QueueState()
        self.assertEqual(len(q.add([(request(), "one"), (request("https://youtu.be/one"), "alias")])), 1)
        q.paused = True
        self.assertEqual(q.eligible(), [])
        q.paused = False
        self.assertEqual(len(q.eligible()), 1)

    def test_recovery_is_paused_and_preserves_terminal_states(self):
        q = QueueState()
        q.add([(request(), "one"), (request("https://example.com/two"), "two")])
        q.jobs[0]["state"] = "processing"
        q.jobs[1]["state"] = "success"
        restored = QueueState(q.jobs)
        self.assertEqual([j["state"] for j in restored.jobs], ["queued", "success"])
        self.assertTrue(restored.paused)
        self.assertEqual(restored.eligible(), [])

    def test_reordering_only_pending_jobs(self):
        q = QueueState(concurrency=1)
        q.add([(request("https://example.com/" + str(i)), str(i)) for i in range(3)])
        q.jobs[0]["state"] = "running"
        q.move(q.jobs[2]["id"], "up")
        self.assertEqual([j["title"] for j in q.jobs], ["0", "2", "1"])
        q.move(q.jobs[0]["id"], "down")
        self.assertEqual(q.jobs[0]["title"], "0")

    def test_range_validation(self):
        self.assertEqual(timestamp("1:02:03.5"), 3723.5)
        self.assertEqual(timestamp("90"), 90)
        self.assertIsNone(timestamp(""))
        for value in ("-1", "nan", "1:60", "0:1:99", "1;calc", "1:2:3:4"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                timestamp(value)
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                download_command("https://example.com/v", d, "mp4", "best", start="10", end="5")
            with self.assertRaises(ValueError):
                download_command("https://example.com/v", d, "mp4", "best", language="en]/b")
            args = download_command("https://example.com/v", d, "mp4", "720", start="30", end="60", language="th")
            self.assertIn("*30-60.0", args)
            self.assertIn("bv[height<=720]+ba[language=th]/b[height<=720][language=th]", args)

    def test_channel_normalization_and_collection_flattening(self):
        self.assertEqual(collection_url("https://www.youtube.com/@channel", "shorts"), "https://www.youtube.com/@channel/shorts")
        self.assertEqual(collection_url("https://www.youtube.com/@channel/videos", "streams"), "https://www.youtube.com/@channel/streams")
        playlist = "https://www.youtube.com/playlist?list=abc"
        self.assertEqual(collection_url(playlist), playlist)
        result = compact_collection({"title": "List", "entries": [{"entries": [{"id": "a", "url": "a", "ie_key": "Youtube", "title": "A"}]}, {"url": "https://youtu.be/a"}, {"url": "https://example.com/private", "availability": "private"}, {"url": "file:///secret"}]})
        self.assertEqual(len(result["entries"]), 1)
        self.assertEqual(result["entries"][0]["url"], "https://www.youtube.com/watch?v=a")

    def test_audio_language_metadata(self):
        info = compact_metadata({"formats": [{"format_id": "140-en", "vcodec": "none", "acodec": "aac", "language": "en", "ext": "m4a"}]})
        self.assertEqual(info["languages"], ["en"])
        self.assertEqual(info["tracks"][0]["id"], "140-en")


if __name__ == "__main__":
    unittest.main()
