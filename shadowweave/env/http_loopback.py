"""Tiny loopback-only HTTP helpers for lab services."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Callable
from urllib.parse import urlparse

LOOPBACK = "127.0.0.1"


class LoopbackHTTPServer:
    """Background HTTP server bound exclusively to 127.0.0.1."""

    def __init__(
        self,
        port: int,
        handler: Callable[["LabRequest"], tuple[int, dict[str, str], Any]],
    ) -> None:
        self.port = port
        self._handler = handler
        self._httpd: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    @property
    def base_url(self) -> str:
        return f"http://{LOOPBACK}:{self.port}"

    def start(self) -> None:
        if self._httpd is not None:
            return
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: Any) -> None:  # noqa: A003
                return

            def _read_body(self) -> bytes:
                length = int(self.headers.get("Content-Length") or 0)
                if length <= 0:
                    return b""
                return self.rfile.read(length)

            def _dispatch(self) -> None:
                parsed = urlparse(self.path)
                req = LabRequest(
                    method=self.command,
                    path=parsed.path,
                    query=parsed.query,
                    headers={k.lower(): v for k, v in self.headers.items()},
                    body=self._read_body(),
                )
                try:
                    status, headers, payload = outer._handler(req)
                except Exception as exc:  # pragma: no cover - defensive
                    status, headers, payload = 500, {}, {"error": str(exc)}
                body = _encode_payload(payload)
                self.send_response(status)
                content_type = headers.get("Content-Type", "application/json")
                self.send_header("Content-Type", content_type)
                for key, value in headers.items():
                    if key.lower() == "content-type":
                        continue
                    self.send_header(key, value)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self) -> None:  # noqa: N802
                self._dispatch()

            def do_POST(self) -> None:  # noqa: N802
                self._dispatch()

            def do_PUT(self) -> None:  # noqa: N802
                self._dispatch()

        try:
            httpd = ThreadingHTTPServer((LOOPBACK, self.port), Handler)
        except OSError as exc:
            raise RuntimeError(
                f"Cannot bind lab service to {LOOPBACK}:{self.port}: {exc}"
            ) from exc
        httpd.daemon_threads = True
        self._httpd = httpd
        self._thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        if self._httpd is None:
            return
        self._httpd.shutdown()
        self._httpd.server_close()
        self._httpd = None
        self._thread = None


class LabRequest:
    """Parsed HTTP request passed to lab handlers."""

    def __init__(
        self,
        method: str,
        path: str,
        query: str,
        headers: dict[str, str],
        body: bytes,
    ) -> None:
        self.method = method
        self.path = path
        self.query = query
        self.headers = headers
        self.body = body

    def json(self) -> Any:
        if not self.body:
            return {}
        return json.loads(self.body.decode("utf-8"))

    def bearer(self) -> str:
        header = self.headers.get("authorization", "")
        if header.lower().startswith("bearer "):
            return header[7:].strip()
        return ""


def _encode_payload(payload: Any) -> bytes:
    if isinstance(payload, bytes):
        return payload
    if isinstance(payload, str):
        return payload.encode("utf-8")
    return json.dumps(payload).encode("utf-8")
