"""Public HTTP(S) egress policy. No TLS interception or credential logging.

The download proxy resolves each connection and connects to the checked address,
including redirects and CDN/media connections. It is not an OS network sandbox;
non-HTTP tool protocols and Chromium DNS rebinding need separate validation.
"""
from contextlib import AbstractContextManager
import ipaddress
import select
import socket
import socketserver
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlsplit


class NetworkPolicy:
    def __init__(self, *, test_loopback=False):
        self.test_loopback = test_loopback

    def check_address(self, address):
        ip = ipaddress.ip_address(address.split("%", 1)[0])
        if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
            ip = ip.ipv4_mapped
        if isinstance(ip, ipaddress.IPv6Address) and ip.sixtofour:
            self.check_address(str(ip.sixtofour))
        if ip.is_multicast or ip.is_reserved or (not ip.is_global and not (self.test_loopback and ip.is_loopback)):
            raise ValueError("ไม่อนุญาตลิงก์ที่เข้าถึงเครือข่ายภายในเครื่องหรือเครือข่ายส่วนตัว")

    def check_host(self, host):
        host = host.rstrip(".").lower()
        if "%" in host or host == "localhost" or host.endswith((".localhost", ".local", ".internal")):
            raise ValueError("ไม่อนุญาตปลายทางเครือข่ายภายใน")
        try:
            ipaddress.ip_address(host)
        except ValueError:
            return
        self.check_address(host)

    def addresses(self, host, port):
        self.check_host(host)
        addresses = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
        if not addresses:
            raise ValueError("ไม่พบปลายทางของลิงก์")
        for _, _, _, _, endpoint in addresses:
            self.check_address(endpoint[0])
        return addresses

    def connect(self, host, port):
        if not 1 <= port <= 65535:
            raise ValueError("Invalid network port")
        error = None
        for family, kind, protocol, _, endpoint in self.addresses(host, port):
            connection = socket.socket(family, kind, protocol)
            connection.settimeout(20)
            try:
                connection.connect(endpoint)  # Never re-resolve the hostname here.
                return connection
            except OSError as exc:
                connection.close()
                error = exc
        raise error or OSError("Connection failed")


PUBLIC_POLICY = NetworkPolicy()


class _Server(socketserver.ThreadingMixIn, HTTPServer):
    daemon_threads = True
    block_on_close = False


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def log_message(self, *args):
        pass

    def handle_proxy(self, tunnel=False):
        upstream = None
        try:
            if tunnel:
                target = urlsplit("//" + self.path)
                host, port = target.hostname, target.port
                if not host or not port or target.username or target.path:
                    raise ValueError("Invalid CONNECT target")
            else:
                target = urlsplit(self.path)
                if target.scheme != "http" or not target.hostname or target.username or target.password:
                    raise ValueError("Only HTTP proxy requests are accepted")
                host, port = target.hostname, target.port or 80
                if self.headers.get("Transfer-Encoding") or int(self.headers.get("Content-Length", "0")):
                    # yt-dlp metadata APIs can POST; forward bounded bodies.
                    if self.headers.get("Transfer-Encoding"):
                        raise ValueError("Chunked request bodies are unsupported")
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 <= size <= 8 * 1024 * 1024:
                    raise ValueError("Request body too large")
            upstream = self.server.policy.connect(host, port)
            if tunnel:
                self.send_response(200, "Connection established")
                self.end_headers()
            else:
                path = (target.path or "/") + ("?" + target.query if target.query else "")
                headers = [(k, v) for k, v in self.headers.items()
                           if k.lower() not in ("host", "connection", "proxy-connection", "proxy-authorization")]
                authority = f"[{host}]" if ":" in host else host
                request = f"{self.command} {path} HTTP/1.0\r\nHost: {authority}:{port}\r\nConnection: close\r\n"
                request += "".join(f"{k}: {v}\r\n" for k, v in headers) + "\r\n"
                upstream.sendall(request.encode("latin-1") + (self.rfile.read(size) if size else b""))
            while True:
                readable, _, _ = select.select([self.connection, upstream], [], [], 20)
                if not readable:
                    break
                for source in readable:
                    payload = source.recv(65536)
                    if not payload:
                        return
                    (upstream if source is self.connection else self.connection).sendall(payload)
        except (OSError, ValueError):
            if upstream is None:
                self.send_error(403, "Public network policy rejected destination")
        finally:
            if upstream:
                upstream.close()
            self.close_connection = True

    def do_CONNECT(self):
        self.handle_proxy(True)

    do_GET = do_HEAD = do_POST = do_PUT = do_DELETE = do_OPTIONS = handle_proxy


class EgressProxy(AbstractContextManager):
    def __enter__(self):
        self.server = _Server(("127.0.0.1", 0), _Handler)
        self.server.policy = PUBLIC_POLICY
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        return self

    def __exit__(self, *args):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
