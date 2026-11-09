"""yt-dlp subprocess adapter. No shell, isolated config, cancellable process tree."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import threading
import math
import re
from contextlib import nullcontext
from pathlib import Path
from urllib.parse import urlsplit, parse_qs

from yt_dw.resources import ROOT, RESOURCE, VENDOR_TOOLS, DATA, FROZEN
from yt_dw.services.platform import FLAGS, process_options, terminate_tree
from yt_dw.services import network


def find_tool(name: str) -> str:
    filename = name + (".exe" if os.name == "nt" else "")
    # One-file releases extract their bundled tools alongside the UI resources.
    directories = (RESOURCE / "tools",) if sys.platform == "darwin" and FROZEN else (ROOT / "tools", RESOURCE / "tools", VENDOR_TOOLS)
    for directory in directories:
        if name == "yt-dlp" and sys.platform == "darwin":
            unpackaged = directory / "yt-dlp-bundle" / "yt-dlp_macos"
            if unpackaged.is_file():
                return str(unpackaged)
        local = directory / filename
        if local.is_file():
            return str(local)
    return "" if FROZEN else (shutil.which(name) or "")


def updatable_tool(name: str) -> str:
    if sys.platform == "darwin":
        raise ValueError("รุ่น Mac อัปเดตทั้งแอป กรุณาดาวน์โหลดรุ่นใหม่")
    executable = Path(find_tool(name))
    if RESOURCE != ROOT and executable.parent == RESOURCE / "tools":
        # Keep updates made by the one-file app after its temporary bundle is removed.
        destination = ROOT / "tools" / executable.name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(executable, destination)
        return str(destination)
    return str(executable)


def validate_url(value: str) -> str:
    if not isinstance(value, str) or any(ord(c) < 32 or ord(c) == 127 for c in value):
        raise ValueError("ลิงก์มีอักขระที่ไม่อนุญาต")
    value = value.strip()
    if not value or len(value) > 8192 or any(c.isspace() for c in value):
        raise ValueError("วางลิงก์วิดีโอหนึ่งลิงก์ โดยไม่มีช่องว่าง")
    try:
        parsed = urlsplit(value)
        valid = parsed.scheme in ("http", "https") and parsed.hostname and not parsed.username and not parsed.password
        _ = parsed.port
    except ValueError:
        valid = False
    if not valid:
        raise ValueError("ลิงก์ไม่ถูกต้อง ใช้ลิงก์ที่เริ่มด้วย https:// หรือ http://")
    network.PUBLIC_POLICY.check_host(parsed.hostname)
    return value


def base_command() -> list[str]:
    executable = find_tool("yt-dlp")
    if not executable:
        raise ValueError("ไม่พบ yt-dlp กรุณาติดตั้ง YT-DW รุ่นที่รวมเครื่องมือครบ")
    args = [executable, "--ignore-config", "--no-plugin-dirs", "--no-playlist", "--encoding", "utf-8",
            "--no-colors", "--socket-timeout", "20", "--retries", "3"]
    deno = find_tool("deno")
    if deno:
        args += ["--js-runtimes", f"deno:{deno}"]
    ffmpeg = find_tool("ffmpeg")
    if ffmpeg:
        args += ["--ffmpeg-location", str(Path(ffmpeg).parent)]
    return args


VIDEO_FORMATS = ("mp4", "mkv", "webm")
AUDIO_FORMATS = ("mp3", "m4a", "aac", "wav", "flac", "opus", "vorbis", "alac")
# yt-dlp cannot embed cover art into WAV; every other audio container accepts it.
EMBED_FORMATS = tuple(f for f in AUDIO_FORMATS if f != "wav")
# PNG makes the crop deterministic: yt-dlp skips conversion when the source is already the target format.
SQUARE_COVER = "ThumbnailsConvertor+ffmpeg_o:-vf \"crop='min(iw,ih)':'min(iw,ih)'\""
# Music tags: release year instead of upload date, first artist as album artist, and no long
# description/synopsis. Empty defaults (|) make the regex skip fields YouTube did not provide.
MUSIC_TAGS = ("%(release_year|)s:(?P<meta_date>\\d{4})", "%(artists.0|)s:(?P<meta_album_artist>.+)",
              ":(?P<meta_description>)", ":(?P<meta_synopsis>)")
# "Artist - Title [id]" when YouTube provides an artist; otherwise the usual "Title [id]".
MUSIC_NAME = "%(artist&{} - |).60B%(title).100B [%(id)s]"


def timestamp(value) -> float | None:
    if value is None or str(value).strip() == "":
        return None
    parts = str(value).strip().split(":")
    if len(parts) > 3 or any(not re.fullmatch(r"\d+(?:\.\d+)?", p) for p in parts):
        raise ValueError("เวลาใช้รูปแบบวินาที, นาที:วินาที หรือ ชั่วโมง:นาที:วินาที")
    if len(parts) > 1 and any(float(p) >= 60 for p in parts[1:]):
        raise ValueError("นาทีและวินาทีหลังเครื่องหมาย : ต้องน้อยกว่า 60")
    result = sum(float(p) * 60 ** i for i, p in enumerate(reversed(parts)))
    if not math.isfinite(result) or result > 604800:
        raise ValueError("เวลาต้องอยู่ระหว่าง 0 ถึง 7 วัน")
    return result


def resource_key(url: str) -> str:
    parsed = urlsplit(url)
    host = (parsed.hostname or "").lower()
    if host == "youtu.be":
        return "youtube:" + parsed.path.strip("/")
    if host == "youtube.com" or host.endswith(".youtube.com"):
        video = parse_qs(parsed.query).get("v", [""])[0]
        if not video and parsed.path.startswith(("/shorts/", "/embed/", "/live/")):
            video = parsed.path.split("/")[2]
        if video:
            return "youtube:" + video
    return url


def collection_url(url: str, channel_tab="videos") -> str:
    url = validate_url(url)
    parsed = urlsplit(url)
    if channel_tab not in ("videos", "shorts", "streams"):
        raise ValueError("ประเภทคลิปของช่องไม่ถูกต้อง")
    if (parsed.hostname or "").lower() in ("youtube.com", "www.youtube.com", "m.youtube.com"):
        path = parsed.path.rstrip("/")
        if path.startswith(("/@", "/channel/", "/c/", "/user/")):
            if path.split("/")[-1] in ("videos", "shorts", "streams", "featured"):
                path = path.rsplit("/", 1)[0]
            return f"https://www.youtube.com{path}/{channel_tab}"
    return url


def compact_collection(info: dict) -> dict:
    entries, seen = [], set()
    def visit(items):
        for entry in items or []:
            if not isinstance(entry, dict):
                continue
            if entry.get("entries") is not None:
                visit(entry["entries"])
                continue
            if entry.get("availability") in ("private", "premium_only", "subscriber_only", "needs_auth") or entry.get("is_live"):
                continue
            url = entry.get("url") or entry.get("webpage_url") or ""
            if not str(url).startswith(("http://", "https://")) and entry.get("webpage_url"):
                url = entry["webpage_url"]
            if not str(url).startswith(("http://", "https://")) and entry.get("id") and "youtube" in str(entry.get("ie_key", "")).lower():
                url = "https://www.youtube.com/watch?v=" + str(entry["id"])
            try:
                url = validate_url(url)
            except ValueError:
                continue
            if resource_key(url) in seen:
                continue
            seen.add(resource_key(url))
            entries.append({"url": url, "title": entry.get("title") or url, "duration": entry.get("duration") or 0})
    visit(info.get("entries") if info.get("entries") is not None else [info])
    return {"title": info.get("title") or "รายการคลิป", "entries": entries}


def download_command(url: str, folder: str, mode: str, quality: str,
                     start="", end="", thumbnail=False, language="", track="", job_id="", embed=False) -> list[str]:
    url = validate_url(url)
    if mode not in (*VIDEO_FORMATS, *AUDIO_FORMATS, "thumbnail") or quality not in ("best", "2160", "1440", "1080", "720", "480", "360"):
        raise ValueError("รูปแบบหรือความละเอียดไม่ถูกต้อง")
    first, last = timestamp(start), timestamp(end)
    if last is not None and last <= (first or 0):
        raise ValueError("เวลาสิ้นสุดต้องมากกว่าเวลาเริ่มต้น")
    if language and not re.fullmatch(r"[a-zA-Z0-9_-]{1,40}", language):
        raise ValueError("รหัสภาษาไม่ถูกต้อง")
    if track and not re.fullmatch(r"[a-zA-Z0-9_.-]{1,80}", track):
        raise ValueError("แทร็กเสียงไม่ถูกต้อง")
    if job_id and not re.fullmatch(r"[a-zA-Z0-9-]{1,80}", job_id):
        raise ValueError("รหัสงานไม่ถูกต้อง")
    if mode == "thumbnail" and (first is not None or last is not None):
        raise ValueError("ภาพปกไม่ใช้ช่วงเวลา กรุณาล้างเวลาเริ่มต้นและสิ้นสุด")
    if not isinstance(embed, bool) or (embed and mode not in EMBED_FORMATS):
        raise ValueError("ฝังปกและข้อมูลเพลงได้เฉพาะไฟล์เสียง ยกเว้น WAV")
    if not find_tool("ffmpeg") or not find_tool("ffprobe"):
        raise ValueError("ไม่พบ FFmpeg / ffprobe เปิด Setup.ps1 เพื่อติดตั้งเครื่องมือ")
    target = Path(folder).expanduser().resolve()
    target.mkdir(parents=True, exist_ok=True)
    suffix = ""
    if mode in VIDEO_FORMATS and quality != "best":
        suffix += f" [{quality}p]"
    if mode == "alac":
        suffix += " [ALAC]"
    if first is not None or last is not None:
        suffix += f" [clip-{first or 0:g}-{last if last is not None else 'end'}]"
    if track or language:
        suffix += " [audio-" + (track or language) + "]"
    args = base_command() + ["--newline", "--progress", "--progress-delta", "0.3",
        "--progress-template", "download:__PROGRESS__%(progress)j",
        "--progress-template", "postprocess:__POST__%(progress)j",
        "--print", "after_move:__FILE__%(filepath)j", "--print", "after_video:__THUMB__%(thumbnails)j", "--no-simulate",
        "--windows-filenames", "--trim-filenames", "160", "--no-overwrites",
        "--match-filters", "!is_live", "-P", str(target),
        "-o", (MUSIC_NAME if embed else "%(title).100B [%(id)s]") + suffix + ".%(ext)s"]
    if job_id:
        args += ["-P", "temp:" + str(DATA / "work" / job_id)]
    if embed:
        # Square PNG cover art plus title/artist/album tags, as shown by music players.
        args += ["--embed-metadata", "--embed-thumbnail", "--convert-thumbnails", "png", "--postprocessor-args", SQUARE_COVER]
        for rule in MUSIC_TAGS:
            args += ["--parse-metadata", rule]
        if thumbnail:
            args += ["--write-thumbnail"]  # Keep the cover file instead of deleting it after embedding.
    elif thumbnail or mode == "thumbnail":
        args += ["--write-thumbnail", "--convert-thumbnails", "jpg"]
    if first is not None or last is not None:
        args += ["--download-sections", f"*{first or 0:g}-{last if last is not None else 'inf'}", "--force-keyframes-at-cuts"]
    audio = track or (f"ba[language={language}]/b[language={language}]" if language else "ba/b")
    if mode == "thumbnail":
        args += ["--skip-download"]
    elif mode in AUDIO_FORMATS:
        args += ["-f", audio, "-x", "--audio-format", mode, "--audio-quality", "0"]
        if mode == "aac":
            args += ["--remux-video", "aac"]
        elif mode == "alac":
            # Some yt-dlp releases discard ALAC's codec option when audio-quality is set.
            args += ["--postprocessor-args", "ExtractAudio+ffmpeg_o:-acodec alac"]
    else:
        cap = "" if quality == "best" else f"[height<={quality}]"
        if track or language:
            selection = f"bv{cap}+{track}" if track else f"bv{cap}+ba[language={language}]/b{cap}[language={language}]"
        else:
            selection = f"bv*{cap}+ba/b{cap}"
        args += ["-f", selection, "-S", "res,vcodec:h264,acodec:aac" if mode == "mp4" else "res"]
        if mode == "webm":
            args += ["--merge-output-format", "mkv", "--recode-video", "webm"]
        else:
            args += ["--merge-output-format", mode, "--remux-video", mode]
    return args + ["--", url]


def parse_event(line: str) -> tuple[str, object]:
    for marker, kind in (("__PROGRESS__", "progress"), ("__POST__", "postprocess"), ("__FILE__", "file"), ("__THUMB__", "thumbnails")):
        if line.startswith(marker):
            try:
                return kind, json.loads(line[len(marker):])
            except (ValueError, TypeError):
                break
    return "log", line.strip()


def compact_metadata(info: dict) -> dict:
    if info.get("is_live"):
        raise ValueError("คลิปนี้กำลังไลฟ์ รอให้ไลฟ์จบแล้วใช้ลิงก์อีกครั้ง")
    thumbnails = info.get("thumbnails") or []
    thumbnail = info.get("thumbnail") or (thumbnails[-1].get("url", "") if thumbnails else "")
    try:
        if not str(thumbnail).startswith("https://"):
            raise ValueError("HTTPS required")
        validate_url(thumbnail)
    except ValueError:
        thumbnail = ""
    heights = sorted({int(f["height"]) for f in info.get("formats", []) if f.get("height") and f.get("vcodec") != "none"}, reverse=True)
    languages = sorted({str(f["language"]) for f in info.get("formats", []) if f.get("language") and f.get("acodec") != "none"})
    tracks = [{"id": str(f["format_id"]), "language": f.get("language") or "", "note": f.get("format_note") or "", "ext": f.get("ext") or "", "abr": f.get("abr") or 0}
              for f in info.get("formats", []) if f.get("format_id") and f.get("vcodec") == "none" and f.get("acodec") != "none"]
    return {"title": info.get("title") or "วิดีโอ", "author": info.get("uploader") or info.get("channel") or "",
            "duration": info.get("duration") or 0, "thumbnail": thumbnail,
            "source": info.get("extractor_key") or "", "heights": heights,
            "id": info.get("id") or "", "languages": languages, "tracks": tracks}


class ProcessRunner:
    def __init__(self):
        self.cancelled = threading.Event()
        self.lock = threading.Lock()
        self.process = None

    def cancel(self):
        self.cancelled.set()
        with self.lock:
            proc = self.process
            if proc is not None and proc.poll() is None:
                terminate_tree(proc)

    def run(self, args: list[str], callback) -> int:
        with self.lock:
            if self.cancelled.is_set():
                return -1
        is_download = Path(args[0]).name in ("yt-dlp", "yt-dlp.exe", "yt-dlp_macos")
        with network.EgressProxy() if is_download else nullcontext() as proxy:
            return self._run(args, callback, proxy)

    def _run(self, args, callback, proxy):
        with self.lock:
            if self.cancelled.is_set():
                return -1
            env = os.environ.copy()
            env["PYTHONIOENCODING"] = "utf-8"
            env["PATH"] = str(ROOT / "tools") + os.pathsep + env.get("PATH", "")
            if proxy:
                args = [args[0], "--proxy", proxy.url, *args[1:]]
                for key in ("http_proxy", "https_proxy", "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "all_proxy"):
                    env[key] = proxy.url
                env["NO_PROXY"] = env["no_proxy"] = ""
            proc = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    text=True, encoding="utf-8", errors="replace",
                                    env=env, **process_options())
            self.process = proc
        try:
            for line in proc.stdout:
                if not self.cancelled.is_set():
                    callback(line.rstrip("\r\n"))
            return proc.wait()
        except BaseException:
            self.cancel()
            proc.wait(timeout=5)
            raise
        finally:
            proc.stdout.close()
            with self.lock:
                self.process = None
