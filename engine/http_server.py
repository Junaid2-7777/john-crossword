"""Loopback HTTP transport, request checks and streaming for the local dashboard."""

from __future__ import annotations

import gzip
import json
import logging
import re
import secrets
import zlib
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import TYPE_CHECKING
from urllib.parse import parse_qs, unquote, urlsplit

from news.acquire import canonical

from . import jobs

if TYPE_CHECKING:
    from .server import App

_MAX_BODY = 32_768


class Reply:
    def __init__(
        self, data, kind="application/json; charset=utf-8", name=None, status=200, *, stream=False
    ):
        self.stream = stream
        self.body = data if stream or isinstance(data, bytes) else canonical(data)
        self.kind = kind
        self.name = name
        self.status = status


def _gzip_chunks(chunks):
    compressor = zlib.compressobj(level=4, wbits=31)
    for chunk in chunks:
        yield compressor.compress(chunk) + compressor.flush(zlib.Z_SYNC_FLUSH)
    yield compressor.flush()


def _accepts_gzip(header):
    for entry in header.lower().split(","):
        encoding, _, options = entry.partition(";")
        if encoding.strip() == "gzip":
            return not re.fullmatch(r"\s*q\s*=\s*0(?:\.0*)?\s*", options)
    return False


class LocalServer(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 32
    allow_reuse_address = False

    def __init__(self, app: App, port=0):
        self.app = app
        super().__init__(("127.0.0.1", port), Handler)
        self.hosts = {f"127.0.0.1:{self.server_port}", f"localhost:{self.server_port}"}
        self.url = f"http://127.0.0.1:{self.server_port}/"


class Handler(BaseHTTPRequestHandler):
    server_version = "John"
    sys_version = ""
    protocol_version = "HTTP/1.1"

    def setup(self):
        super().setup()
        self.connection.settimeout(12)

    def handle(self):
        # A closing tab can reset an idle keep-alive socket between requests.
        try:
            super().handle()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            self.close_connection = True

    def log_message(self, format, *args):
        pass

    def _check(self):
        host = self.headers.get("Host")
        if host not in self.server.hosts or len(self.headers.get_all("Host", [])) != 1:
            raise PermissionError("Use the local dashboard address")
        if self.headers.get("Origin") not in (None, "http://" + host):
            raise PermissionError("Only the local dashboard can reach the engine")
        if self.headers.get("Sec-Fetch-Site") not in (None, "none", "same-origin"):
            raise PermissionError("Open this page directly on localhost")
        if self.command == "POST":
            token = self.headers.get("X-John-Session", "")
            if not token.isascii() or not secrets.compare_digest(token, self.server.app.token):
                raise PermissionError("Reload the dashboard to refresh this session")

    def _reply(self, response):
        data = response.body
        chunked = response.stream and self.request_version == "HTTP/1.1"
        compressed = (
            (response.stream or len(data) > 2048)
            and _accepts_gzip(self.headers.get("Accept-Encoding", ""))
            and (response.kind.startswith(("text/", "application/json", "image/svg")))
        )
        if compressed:
            data = (
                _gzip_chunks(data) if response.stream else gzip.compress(data, compresslevel=4, mtime=0)
            )
        self.send_response(response.status)
        self.send_header("Content-Type", response.kind)
        if not response.stream:
            self.send_header("Content-Length", str(len(data)))
        elif chunked:
            self.send_header("Transfer-Encoding", "chunked")
        else:
            self.send_header("Connection", "close")
            self.close_connection = True
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; base-uri 'none'; frame-ancestors 'none'; object-src 'none';"
            " script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; font-src 'self' data:;"
            " img-src 'self' data: blob:; connect-src 'self'; form-action 'self'",
        )
        if compressed:
            self.send_header("Content-Encoding", "gzip")
            self.send_header("Vary", "Accept-Encoding")
        if response.name:
            if not re.fullmatch(r"[A-Za-z0-9._-]+", response.name):
                raise ValueError("Invalid file name")
            self.send_header("Content-Disposition", f'attachment; filename="{response.name}"')
        self.end_headers()
        if self.command == "HEAD":
            return
        if not response.stream:
            self.wfile.write(data)
            return
        for chunk in data:
            if chunk:
                if chunked:
                    chunk = f"{len(chunk):X}\r\n".encode() + chunk + b"\r\n"
                self.wfile.write(chunk)
        if chunked:
            self.wfile.write(b"0\r\n\r\n")

    def _route(self):
        self._check()
        target = urlsplit(self.path)
        if target.scheme or target.netloc or len(self.path) > 2048:
            raise ValueError("Use a local route")
        path = unquote(target.path)
        if self.command != "POST":
            params = parse_qs(target.query, max_num_fields=12)
            return self.server.app.get(path, {k: v[-1] for k, v in params.items()})
        if self.headers.get_content_type() != "application/json" or self.headers.get(
            "Transfer-Encoding"
        ):
            raise ValueError("Expected a JSON request")
        size = int(self.headers.get("Content-Length", "0"))
        if size <= 0 or size > _MAX_BODY or len(self.headers.get_all("Content-Length", [])) != 1:
            raise ValueError("Invalid request size")
        return self.server.app.post(path, json.loads(self.rfile.read(size)))

    def do_GET(self):
        try:
            response = self._route()
        except Exception as exc:
            if isinstance(exc, PermissionError):
                status = HTTPStatus.FORBIDDEN
            elif isinstance(exc, LookupError):
                status = HTTPStatus.NOT_FOUND
            elif isinstance(exc, jobs.Busy):
                status = HTTPStatus.CONFLICT
            elif isinstance(exc, (TypeError, ValueError)):
                status = HTTPStatus.BAD_REQUEST
            else:
                logging.exception("Local request failed")
                status = HTTPStatus.INTERNAL_SERVER_ERROR
            self.close_connection = True
            message = (
                str(exc) if status < 500 else "Local engine error. See the Python window for details."
            )
            response = Reply({"error": message}, status=status)
        try:
            self._reply(response)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, TimeoutError):
            self.close_connection = True
        except Exception:
            # Headers are already committed. An incomplete chunked body signals
            # failure to the client without mixing error text into its download.
            logging.exception("Local response interrupted")
            self.close_connection = True

    do_POST = do_GET
    do_HEAD = do_GET
