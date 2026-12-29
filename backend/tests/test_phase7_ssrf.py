"""Controlled DNS switch tests: a local server must never receive rebound traffic."""

from __future__ import annotations

import os
import socket
import socketserver
import sys
import threading
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
for folder in ("crawl-render-audit", "freshness-corroboration", "engagement-audit"):
    sys.path.insert(0, str(ROOT / "skills" / folder / "scripts"))

import check_engagement  # noqa: E402
import check_technical  # noqa: E402
import check_trust  # noqa: E402


def test_dns_rebind_at_connection_cannot_reach_local_http_service():
    requests = []

    class LocalService(socketserver.StreamRequestHandler):
        def handle(self):
            requests.append(self.rfile.readline())
            self.wfile.write(b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\nok")

    with socketserver.TCPServer(("127.0.0.1", 0), LocalService) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        port = server.server_address[1]
        target = f"http://rebind.example:{port}/"
        original = socket.getaddrinfo
        for fetch in (check_technical.fetch_url, check_trust.fetch_page_with_headers, check_engagement.fetch_page):
            resolutions = []

            def changing_dns(host, requested_port, *args, resolutions=resolutions, **kwargs):
                if host != "rebind.example":
                    return original(host, requested_port, *args, **kwargs)
                resolutions.append(host)
                address = "93.184.216.34" if len(resolutions) == 1 else "127.0.0.1"
                return [(socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", (address, requested_port))]

            with patch.object(socket, "getaddrinfo", side_effect=changing_dns), patch.dict(
                os.environ, {"HTTP_PROXY": f"http://127.0.0.1:{port}",
                             "HTTPS_PROXY": f"http://127.0.0.1:{port}", "NO_PROXY": ""}
            ):
                fetch(target)
            assert len(resolutions) >= 2, fetch.__name__
            assert not requests, f"{fetch.__name__} reached the controlled local service"
        server.shutdown()
        thread.join(timeout=3)
