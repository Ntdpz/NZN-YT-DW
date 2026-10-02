"""Real downloads from a temporary local HTTP server; no mock yt-dlp/FFmpeg."""
import functools
import http.server
import json
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "src"))
from yt_dw.services import network
network.PUBLIC_POLICY = network.NetworkPolicy(test_loopback=True)
from yt_dw.services.downloader import FLAGS, ProcessRunner, compact_metadata, download_command, find_tool, base_command, parse_event


def main():
    with tempfile.TemporaryDirectory(prefix="ytdw-integration-") as directory:
        root = Path(directory)
        source = root / "source.mp4"
        subprocess.run([find_tool("ffmpeg"), "-v", "error", "-f", "lavfi", "-i", "testsrc=size=320x180:rate=24", "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=44100", "-t", "2", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-y", str(source)], check=True, creationflags=FLAGS)
        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(root))
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{server.server_port}/source.mp4"
        try:
            info = subprocess.run(base_command() + ["--dump-single-json", "--skip-download", "--", url], capture_output=True, text=True, encoding="utf-8", check=True, creationflags=FLAGS)
            assert compact_metadata(json.loads(info.stdout))["title"] == "source"
            for mode in ("mp4", "mp3"):
                events = []
                result = ProcessRunner().run(download_command(url, str(root / "ไฟล์ทดสอบ" / mode), mode, "best"), lambda line: events.append(parse_event(line)))
                assert result == 0, events
                files = [Path(value) for kind, value in events if kind == "file"]
                assert len(files) == 1 and files[0].is_file(), events
                assert files[0].suffix == "." + mode
                probe = subprocess.run([find_tool("ffprobe"), "-v", "error", "-show_streams", "-of", "json", str(files[0])], capture_output=True, encoding="utf-8", check=True, creationflags=FLAGS)
                streams = json.loads(probe.stdout)["streams"]
                assert any(s["codec_type"] == "audio" for s in streams)
                assert mode == "mp3" or any(s["codec_type"] == "video" for s in streams)
                assert any(kind == "progress" for kind, value in events), events
                # A repeat preserves the existing file and still reports its final path.
                before = files[0].stat().st_mtime_ns
                repeated = []
                assert ProcessRunner().run(download_command(url, str(files[0].parent), mode, "best"), lambda line: repeated.append(parse_event(line))) == 0
                assert files[0].stat().st_mtime_ns == before
                assert any(kind == "file" for kind, value in repeated)
                print(f"PASS: metadata, {mode}, Unicode path, progress, ffprobe, no overwrite")
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    main()
