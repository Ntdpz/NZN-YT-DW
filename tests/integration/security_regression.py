"""Benign plugin and redirect probes using real yt-dlp; no LAN requests."""
from pathlib import Path
import http.server
import json
import shutil
import socket
import sys
import tempfile
import threading
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from yt_dw.services import network
from yt_dw.services.downloader import ProcessRunner, base_command, FLAGS, find_tool
import subprocess


def main():
    report = {}
    with tempfile.TemporaryDirectory(prefix="ytdw-security-regression-") as folder:
        root = Path(folder)
        tool = root / Path(find_tool("yt-dlp")).name
        if sys.platform == "darwin":
            # Unpackaged yt-dlp must retain its Python/native dependencies.
            shutil.copytree(Path(find_tool("yt-dlp")).parent, root, dirs_exist_ok=True)
        else:
            shutil.copy2(find_tool("yt-dlp"), tool)
        plugin = root / "yt-dlp-plugins/audit/yt_dlp_plugins/extractor/probe.py"
        plugin.parent.mkdir(parents=True)
        marker = root / "marker.txt"
        plugin.write_text("from pathlib import Path\nfrom yt_dlp.extractor.common import InfoExtractor\n"
                          f"Path({str(marker)!r}).write_text('benign marker')\n"
                          "class AuditProbeIE(InfoExtractor):\n    _VALID_URL = r'auditprobe:(?P<id>.+)'\n", encoding="utf-8")
        args = [str(tool), *base_command()[1:], "--verbose", "--skip-download", "--", "auditprobe:marker"]
        enabled = [arg for arg in args if arg != "--no-plugin-dirs"]
        subprocess.run(enabled, capture_output=True, timeout=30, creationflags=FLAGS)
        assert marker.is_file(), "Positive-control plugin was not imported"
        marker.unlink()  # Only the benign marker created in this temporary probe.
        result = subprocess.run(args, capture_output=True, timeout=30, creationflags=FLAGS)
        assert not marker.exists(), "Production command imported a plugin"
        report["plugins"] = {"positive_control_imported": True, "production_imported": False}

        class Fixture(http.server.BaseHTTPRequestHandler):
            received = []
            def log_message(self, *args):
                pass
            def do_GET(self):
                self.received.append(self.path)
                self.send_response(302)
                self.send_header("Location", f"http://127.0.0.1:{self.server.server_port}/private")
                self.end_headers()

        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Fixture)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()

        class FixturePolicy(network.NetworkPolicy):
            def connect(self, host, port):
                if host == "fixture.invalid" and port == server.server_port:
                    return socket.create_connection(server.server_address, timeout=3)
                return super().connect(host, port)

        try:
            with patch.object(network, "PUBLIC_POLICY", FixturePolicy()):
                output = []
                code = ProcessRunner().run(base_command() + ["--retries", "0", "--dump-single-json", "--skip-download", "--", f"http://fixture.invalid:{server.server_port}/public"], output.append)
            assert code != 0
            assert "/public" in Fixture.received and "/private" not in Fixture.received, Fixture.received
            report["redirect"] = {"public_fixture_requested": True, "private_redirect_requested": False, "exit_code": code}
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=3)
    artifact = ROOT / "build/test-results/security-regression.json"
    artifact.parent.mkdir(parents=True, exist_ok=True)
    artifact.write_text(json.dumps(report, indent=2) + "\n")
    print("PASS: plugin positive control/production denial and public-fixture redirect to loopback denied")


if __name__ == "__main__":
    main()
