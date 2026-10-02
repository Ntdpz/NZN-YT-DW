import hashlib
import ipaddress
import json
from pathlib import Path
import socket
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from yt_dw.services import network
from yt_dw.services.downloader import base_command, compact_collection, compact_metadata, validate_url
from yt_dw.services.platform import data_directory, reveal_command
from yt_dw.services.updater import install_verified, verify_payload, official_url, RequiredProxy


class SecurityTests(unittest.TestCase):
    def test_private_control_and_ipv6_urls_denied(self):
        for url in ("http://127.0.0.1/a", "http://192.168.1.1", "http://169.254.169.254", "http://224.0.0.1", "http://[::1]", "http://[::ffff:127.0.0.1]", "http://localhost", "https://a.local", "https://example.com/\x00", "https://example.com/\x7f"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                validate_url(url)

    def test_plugins_disabled_in_shared_command(self):
        self.assertIn("--no-plugin-dirs", base_command())

    def test_metadata_private_thumbnail_and_collection_removed(self):
        self.assertEqual(compact_metadata({"thumbnail": "https://127.0.0.1/private"})["thumbnail"], "")
        self.assertEqual(compact_collection({"entries": [{"url": "http://10.0.0.1/a"}]})["entries"], [])

    def test_dns_mixed_public_private_and_rebinding_connect(self):
        private = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.0.0.1", 443))]
        public = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))]
        with patch("socket.getaddrinfo", return_value=public + private), self.assertRaises(ValueError):
            network.NetworkPolicy().addresses("example.com", 443)
        with patch("socket.getaddrinfo", return_value=public) as dns, patch("socket.socket") as connection:
            network.NetworkPolicy().connect("example.com", 443)
            connection.return_value.connect.assert_called_once_with(("93.184.216.34", 443))
            dns.assert_called_once()

    def test_proxy_denies_private_http_and_connect(self):
        with network.EgressProxy() as proxy:
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({"http": proxy.url, "https": proxy.url}))
            # urllib bypasses local hosts; use the wire protocol to test the proxy itself.
            for request in (b"GET http://127.0.0.1:9/ HTTP/1.0\r\n\r\n", b"CONNECT 169.254.169.254:443 HTTP/1.0\r\n\r\n"):
                with socket.create_connection(proxy.server.server_address, timeout=3) as sock:
                    sock.sendall(request)
                    self.assertIn(b"403", sock.recv(1024).split(b"\r\n")[0])

    def test_update_missing_mismatch_cancel_and_atomic_backup(self):
        with tempfile.TemporaryDirectory() as folder:
            target, staged = Path(folder) / "yt-dlp.exe", Path(folder) / "stage"
            target.write_bytes(b"original")
            staged.write_bytes(b"updated")
            expected = hashlib.sha256(b"updated").hexdigest()
            stop = threading.Event()
            for checksum in (None, "", "0" * 64):
                with self.assertRaises(ValueError):
                    install_verified(staged, target, checksum, stop)
                self.assertEqual(target.read_bytes(), b"original")
            stop.set()
            with self.assertRaises(InterruptedError):
                install_verified(staged, target, expected, stop)
            stop.clear()
            with patch("os.replace", side_effect=OSError("interrupted")), self.assertRaises(OSError):
                install_verified(staged, target, expected, stop)
            self.assertEqual(target.read_bytes(), b"original")
            backup = install_verified(staged, target, expected, stop)
            self.assertEqual(target.read_bytes(), b"updated")
            self.assertEqual(backup.read_bytes(), b"original")
            self.assertEqual(len(list(Path(folder).glob("*.backup"))), 2)

    def test_update_official_https_only(self):
        for url in ("http://github.com/x", "https://github.com.evil/x", "https://user@github.com/x", "https://github.com:99/x"):
            with self.assertRaises(ValueError):
                official_url(url)

    def test_update_proxy_cannot_be_bypassed_by_no_proxy(self):
        with patch.dict("os.environ", {"NO_PROXY": "*", "no_proxy": "*"}), network.EgressProxy() as proxy:
            opener = urllib.request.build_opener(RequiredProxy({"https": proxy.url}))
            with self.assertRaises(urllib.error.URLError) as caught:
                opener.open("https://127.0.0.1:9/", timeout=3)
            self.assertIn("403", str(caught.exception))


class PlatformTests(unittest.TestCase):
    def test_mac_persistent_data_outside_bundle_and_windows_unchanged(self):
        root = Path("/Applications/YT-DW.app/Contents/MacOS")
        self.assertEqual(data_directory(root, "darwin", "/Users/test"), Path("/Users/test/Library/Application Support/YT-DW"))
        self.assertEqual(data_directory(root, "win32"), root / "data")

    def test_finder_reveals_media_without_execution(self):
        path = Path("เพลง ; test.mp4")
        self.assertEqual(reveal_command(path, "darwin"), ["/usr/bin/open", "-R", str(path.resolve())])

    def test_frozen_mac_does_not_load_external_tools(self):
        import yt_dw.services.downloader as downloader
        with patch.object(downloader.sys, "platform", "darwin"), patch.object(downloader, "FROZEN", True), tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "tools").mkdir()
            (root / "tools" / "yt-dlp").write_bytes(b"planted")
            with patch.object(downloader, "ROOT", root), patch.object(downloader, "RESOURCE", root / "resource"), patch.object(downloader.shutil, "which", return_value="evil"):
                self.assertEqual(downloader.find_tool("yt-dlp"), "")
                with self.assertRaises(ValueError):
                    downloader.updatable_tool("yt-dlp")
