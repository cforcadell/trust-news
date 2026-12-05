"""Loopback-only HTTPS bridge for an isolated Chrome E2E run through mTLS.

Chrome talks to a temporary local TLS endpoint; the bridge presents the
operator's client certificate to the single allowed upstream host. The public
edge is checked separately without this bridge, both with and without mTLS.
"""

from __future__ import annotations

import select
import socket
import socketserver
import ssl
import subprocess
import threading
from pathlib import Path


class _Handler(socketserver.BaseRequestHandler):
    def handle(self) -> None:
        bridge: "BrowserBridge" = self.server.bridge  # type: ignore[attr-defined]
        self.request.settimeout(10)
        header = bytearray()
        while b"\r\n\r\n" not in header and len(header) < 8192:
            chunk = self.request.recv(1024)
            if not chunk:
                return
            header.extend(chunk)
        first = bytes(header).split(b"\r\n", 1)[0]
        if first != f"CONNECT {bridge.host}:443 HTTP/1.1".encode():
            self.request.sendall(b"HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\n\r\n")
            return
        self.request.sendall(b"HTTP/1.1 200 Connection Established\r\n\r\n")
        downstream = None
        upstream = None
        try:
            downstream = bridge.server_tls.wrap_socket(self.request, server_side=True)
            raw = socket.create_connection((bridge.host, 443), timeout=12)
            upstream = bridge.client_tls.wrap_socket(raw, server_hostname=bridge.host)
            downstream.settimeout(None)
            upstream.settimeout(None)
            sockets = (downstream, upstream)
            while True:
                ready, _, _ = select.select(sockets, [], [], 35)
                if not ready:
                    break
                for source in ready:
                    data = source.recv(65536)
                    if not data:
                        return
                    target = upstream if source is downstream else downstream
                    target.sendall(data)
        except (OSError, ssl.SSLError):
            return
        finally:
            if upstream is not None:
                upstream.close()
            if downstream is not None:
                downstream.close()


class _Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = False
    daemon_threads = True


class BrowserBridge:
    def __init__(self, *, host: str, cert: Path, key: Path, private_dir: Path):
        if not host or "/" in host or ":" in host or host == "localhost":
            raise ValueError("Invalid upstream hostname")
        self.host = host
        self.cert_path = private_dir / "browser-bridge.crt"
        self.key_path = private_dir / "browser-bridge.key"
        result = subprocess.run([
            "openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
            "-subj", f"/CN={host}", "-addext", f"subjectAltName=DNS:{host}",
            "-keyout", str(self.key_path), "-out", str(self.cert_path),
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
        if result.returncode:
            raise RuntimeError("Could not create ephemeral browser bridge certificate")
        self.key_path.chmod(0o600)
        self.cert_path.chmod(0o600)
        self.server_tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        self.server_tls.load_cert_chain(str(self.cert_path), str(self.key_path))
        self.server_tls.set_alpn_protocols(["http/1.1"])
        self.client_tls = ssl.create_default_context()
        self.client_tls.load_cert_chain(str(cert), str(key))
        self.client_tls.set_alpn_protocols(["http/1.1"])
        self.server = _Server(("127.0.0.1", 0), _Handler)
        self.server.bridge = self  # type: ignore[attr-defined]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.server.server_address[1]}"

    def close(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)
        self.key_path.unlink(missing_ok=True)
        self.cert_path.unlink(missing_ok=True)
