"""Real yt-dlp/FFmpeg coverage for formats, cuts, thumbnails and HLS audio languages."""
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
from yt_dw.services.downloader import FLAGS, ProcessRunner, base_command, compact_metadata, download_command, find_tool, parse_event


def ffmpeg(*args):
    subprocess.run([find_tool("ffmpeg"), "-v", "error", "-y", *args], check=True, creationflags=FLAGS)


def probe(path):
    result = subprocess.run([find_tool("ffprobe"), "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)], capture_output=True, encoding="utf-8", check=True, creationflags=FLAGS)
    return json.loads(result.stdout)


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def main():
    with tempfile.TemporaryDirectory(prefix="ytdw-advanced-") as directory:
        root = Path(directory)
        ffmpeg("-f", "lavfi", "-i", "testsrc=size=320x180:rate=24", "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=44100", "-t", "3", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(root / "source.mp4"))
        ffmpeg("-f", "lavfi", "-i", "color=c=blue:s=320x180", "-frames:v", "1", str(root / "cover.jpg"))
        ffmpeg("-i", str(root / "source.mp4"), "-an", "-c:v", "copy", "-hls_time", "1", "-hls_playlist_type", "vod", str(root / "v.m3u8"))
        for language, frequency in (("en", "440"), ("th", "880")):
            ffmpeg("-f", "lavfi", "-i", f"sine=frequency={frequency}:sample_rate=44100", "-t", "3", "-c:a", "aac", "-hls_time", "1", "-hls_playlist_type", "vod", str(root / f"{language}.m3u8"))
        (root / "master.m3u8").write_text('#EXTM3U\n#EXT-X-MEDIA:TYPE=AUDIO,GROUP-ID="aud",NAME="English",LANGUAGE="en",DEFAULT=YES,AUTOSELECT=YES,URI="en.m3u8"\n#EXT-X-MEDIA:TYPE=AUDIO,GROUP-ID="aud",NAME="Thai",LANGUAGE="th",DEFAULT=NO,AUTOSELECT=YES,URI="th.m3u8"\n#EXT-X-STREAM-INF:BANDWIDTH=300000,RESOLUTION=320x180,CODECS="avc1.64000d,mp4a.40.2",AUDIO="aud"\nv.m3u8\n', encoding="utf-8")
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(QuietHandler, directory=str(root)))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        origin = f"http://127.0.0.1:{server.server_port}"
        (root / "page.html").write_text(f'<html><head><title>Thumbnail test</title><meta property="og:video" content="{origin}/source.mp4"><meta property="og:image" content="{origin}/cover.jpg"></head><body></body></html>', encoding="utf-8")
        def download(mode, url=None, **options):
            events = []
            args = download_command(url or origin + "/source.mp4", str(root / "output" / mode), mode, "best", **options)
            code = ProcessRunner().run(args, lambda line: events.append(parse_event(line)))
            assert code == 0, (mode, events[-12:])
            files = [Path(v) for k, v in events if k == "file" and isinstance(v, str) and Path(v).is_file()]
            for k, value in events:
                if k == "thumbnails" and isinstance(value, list):
                    files.extend(Path(item["filepath"]) for item in value if item.get("filepath") and Path(item["filepath"]).is_file())
            assert files, (mode, events[-12:])
            return list(dict.fromkeys(files)), events
        try:
            for mode, ext in (("mkv", ".mkv"), ("webm", ".webm"), ("m4a", ".m4a"), ("aac", ".aac"), ("wav", ".wav"), ("flac", ".flac"), ("opus", ".opus"), ("vorbis", ".ogg"), ("alac", ".m4a")):
                files, _ = download(mode)
                assert files[0].suffix == ext, files
                streams = probe(files[0])["streams"]
                assert any(s["codec_type"] == "audio" for s in streams)
                if mode in ("mkv", "webm"):
                    assert any(s["codec_type"] == "video" for s in streams)
                if mode == "alac":
                    assert any(s["codec_name"] == "alac" for s in streams), (streams, _)
                print("PASS format:", mode, flush=True)
            files, _ = download("mp4", start="0:00.5", end="0:01.5")
            assert abs(float(probe(files[0])["format"]["duration"]) - 1) < .25
            assert "clip-" in files[0].name
            print("PASS exact time range and distinct output name", flush=True)
            files, events = download("thumbnail", url=origin + "/page.html")
            assert any(p.suffix == ".jpg" for p in files), (files, events)
            print("PASS standalone JPG thumbnail", flush=True)
            files, _ = download("mp4", url=origin + "/page.html", thumbnail=True)
            assert {p.suffix for p in files} == {".mp4", ".jpg"}, files
            print("PASS video with JPG thumbnail", flush=True)
            info = subprocess.run(base_command() + ["--dump-single-json", "--skip-download", "--", origin + "/master.m3u8"], capture_output=True, text=True, encoding="utf-8", check=True, creationflags=FLAGS)
            metadata = compact_metadata(json.loads(info.stdout))
            assert set(metadata["languages"]) == {"en", "th"}, (metadata, json.loads(info.stdout).get("formats"))
            files, _ = download("m4a", url=origin + "/master.m3u8", language="th")
            # The selected stream is 880Hz; compare decoded energy to the English 440Hz track.
            import array
            import math
            raw = subprocess.run([find_tool("ffmpeg"), "-v", "error", "-i", str(files[0]), "-f", "f32le", "-ac", "1", "-ar", "8000", "-"], capture_output=True, check=True, creationflags=FLAGS).stdout
            samples = array.array("f", raw)
            def energy(frequency):
                real = sum(x * math.cos(2 * math.pi * frequency * i / 8000) for i, x in enumerate(samples))
                imag = sum(x * math.sin(2 * math.pi * frequency * i / 8000) for i, x in enumerate(samples))
                return real * real + imag * imag
            assert energy(880) > energy(440) * 100, "Wrong language audio stream"
            track = next(t["id"] for t in metadata["tracks"] if t["language"] == "en")
            files, _ = download("mp3", url=origin + "/master.m3u8", track=track)
            assert "audio-" in files[0].name
            print("PASS language discovery, Thai 880Hz audio selection, specific English track", flush=True)
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    main()
