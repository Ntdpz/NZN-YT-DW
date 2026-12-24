"""Checksum-required Windows update transaction; macOS bundles stay immutable."""
import hashlib
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
import time
from urllib.parse import urlsplit
import urllib.request

from yt_dw.services.network import EgressProxy

RELEASES = "https://github.com/Ntdpz/NZN-YT-DW/releases"
TOOL_LATEST = "https://api.github.com/repos/yt-dlp/yt-dlp/releases/latest"


def verify_payload(path, expected):
    if not isinstance(expected, str) or not re.fullmatch(r"[a-fA-F0-9]{64}", expected):
        raise ValueError("ไม่มี SHA256 ที่ตรวจสอบได้ จึงไม่ติดตั้งอัปเดต")
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    if digest.hexdigest() != expected.lower():
        raise ValueError("SHA256 ไม่ตรง จึงไม่ติดตั้งอัปเดต")


def install_verified(staged, destination, expected, cancelled):
    verify_payload(staged, expected)
    if cancelled.is_set():
        raise InterruptedError("ยกเลิกการอัปเดต")
    destination = Path(destination)
    # Keep each existing version for recovery. Never overwrite a prior backup.
    backup = destination.with_name(destination.name + f".{time.time_ns()}.backup")
    shutil.copy2(destination, backup)
    if cancelled.is_set():
        raise InterruptedError("ยกเลิกการอัปเดต · เก็บรุ่นเดิมไว้แล้ว")
    os.replace(staged, destination)
    return backup


def official_url(url):
    parsed = urlsplit(url)
    if parsed.scheme != "https" or parsed.username or parsed.password or parsed.port not in (None, 443) or parsed.hostname not in (
        "api.github.com", "github.com", "release-assets.githubusercontent.com", "objects.githubusercontent.com"):
        raise ValueError("ปลายทางอัปเดตไม่ใช่ HTTPS ของผู้เผยแพร่ที่อนุญาต")
    return url


class _Redirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return super().redirect_request(req, fp, code, msg, headers, official_url(newurl))


class RequiredProxy(urllib.request.ProxyHandler):
    def proxy_open(self, request, proxy, protocol):
        # urllib's default handler honors inherited NO_PROXY/system bypass
        # entries. This transaction must always use the checked egress path.
        request.set_proxy(urlsplit(proxy).netloc, "http")
        return None  # HTTPSHandler retains TLS verification through CONNECT.


@contextmanager
def release_fetcher(cancelled=None):
    with EgressProxy() as proxy:
        opener = urllib.request.build_opener(RequiredProxy({"http": proxy.url, "https": proxy.url}), _Redirect())

        def fetch(url, limit, target=None, *, accept="application/octet-stream", progress=None):
            request = urllib.request.Request(official_url(url), headers={"User-Agent": "YT-DW", "Accept": accept})
            chunks, size = [], 0
            deadline = time.monotonic() + 900
            with opener.open(request, timeout=20) as response:
                official_url(response.url)
                while True:
                    if cancelled and cancelled.is_set():
                        raise InterruptedError("ยกเลิกการอัปเดต")
                    if time.monotonic() > deadline:
                        raise TimeoutError("ดาวน์โหลดอัปเดตเกินเวลาที่กำหนด")
                    chunk = response.read1(1024 * 1024)
                    if not chunk:
                        break
                    size += len(chunk)
                    if size > limit:
                        raise ValueError("ไฟล์อัปเดตใหญ่เกินขอบเขต")
                    if target:
                        target.write(chunk)
                    else:
                        chunks.append(chunk)
                    if progress:
                        progress(size)
            return size if target else b"".join(chunks)

        yield fetch


def tool_release(fetch):
    metadata = json.loads(fetch(TOOL_LATEST, 1024 * 1024, accept="application/vnd.github+json"))
    if not isinstance(metadata, dict) or metadata.get("draft") is not False or metadata.get("prerelease") is not False:
        raise ValueError("ข้อมูลรุ่น yt-dlp ไม่ถูกต้อง")
    tool_version(metadata.get("tag_name"))
    return metadata


def tool_version(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}\.\d{2}\.\d{2}(?:\.\d{1,4})?", value, flags=re.ASCII):
        raise ValueError("อ่านหมายเลขรุ่น yt-dlp ไม่ได้")
    parts = tuple(map(int, value.split(".")))
    return (*parts, 0) if len(parts) == 3 else parts


def update_windows_tool(destination, cancelled, log, *, metadata=None):
    with release_fetcher(cancelled) as fetch:
        if metadata is None:
            metadata = tool_release(fetch)
        assets = {item["name"]: item for item in metadata["assets"]}
        asset, checksums = assets["yt-dlp.exe"], assets["SHA2-256SUMS"]
        sums = fetch(checksums["browser_download_url"], 1024 * 1024).decode("utf-8")
        matches = [line.split()[0] for line in sums.splitlines() if len(line.split()) == 2 and line.split()[1].lstrip("*") == "yt-dlp.exe"]
        if len(matches) != 1 or not re.fullmatch(r"[a-fA-F0-9]{64}", matches[0]):
            raise ValueError("ไม่พบ SHA256 ของ yt-dlp จึงไม่ติดตั้งอัปเดต")
        expected = matches[0].lower()
        if asset.get("digest") and asset["digest"] != "sha256:" + expected:
            raise ValueError("ข้อมูล checksum ของผู้เผยแพร่ไม่ตรงกัน")
        destination = Path(destination)
        with tempfile.NamedTemporaryFile(prefix=".yt-dlp-update-", dir=destination.parent, delete=False) as stream:
            staged = Path(stream.name)
            try:
                fetch(asset["browser_download_url"], 128 * 1024 * 1024, stream)
                stream.flush()
                os.fsync(stream.fileno())
            except BaseException:
                stream.close()
                staged.unlink(missing_ok=True)
                raise
        try:
            backup = install_verified(staged, destination, expected, cancelled)
            log("อัปเดต yt-dlp แล้ว · SHA256 ถูกต้อง · สำรองรุ่นเดิม: " + str(backup))
        finally:
            staged.unlink(missing_ok=True)
