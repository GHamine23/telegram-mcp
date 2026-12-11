"""Internet mode for the account tool: one Telegram session, many apps, one address.

Started by `server.py --http`. Every app (Claude Code, Claude on the web and
phone, Claude Duet, Antigravity) connects to the same address, so the Telegram
login is used by one connection only.

  POST /mcp          the MCP endpoint (Streamable HTTP, JSON answers), needs the key
  GET  /files/NAME   a file the tool downloaded, needs the key
  GET  /health       "ok", no key: for the host's health check and keep-awake pings

The access key is TELEGRAM_MCP_KEY. Requests send it as  Authorization: Bearer KEY.
"""

import hmac
import json
import os
import sys
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote, unquote

MAX_BODY = 10 * 1024 * 1024


def serve(answer, tg, downloads: Path) -> None:
    key = os.environ.get("TELEGRAM_MCP_KEY", "").strip()
    if len(key) < 32:
        sys.exit("TELEGRAM_MCP_KEY is missing or shorter than 32 characters: refusing to start without it")
    sessions = {}
    lock = threading.Lock()

    def warm():                     # sign in at start, so the first request is fast
        try:
            tg.submit(tg.connect(), 120)
            print("telegram: connected", file=sys.stderr, flush=True)
        except Exception as exc:
            print(f"telegram: not connected yet: {type(exc).__name__}: {exc}", file=sys.stderr, flush=True)
    threading.Thread(target=warm, daemon=True).start()

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        server_version = "telegram-mcp"
        sys_version = ""

        def log_message(self, *args):          # no request log: paths could carry file names
            pass

        def reply(self, code, body=b"", kind="text/plain; charset=utf-8", headers=None):
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            for k, v in (headers or {}).items():
                self.send_header(k, v)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def allowed(self):
            got = self.headers.get("Authorization", "")
            if got.startswith("Bearer ") and hmac.compare_digest(got[7:].strip().encode(), key.encode()):
                return True
            self.reply(401, b"access key required\n", headers={"WWW-Authenticate": "Bearer"})
            return False

        def do_HEAD(self):
            self.do_GET()

        def do_GET(self):
            path = self.path.split("?", 1)[0]
            if path in ("/", "/health"):
                return self.reply(200, b"ok\n")
            if path == "/mcp":
                return self.reply(405, b"use POST\n", headers={"Allow": "POST, DELETE"})
            if path.startswith("/files/"):
                if not self.allowed():
                    return
                name = Path(unquote(path[len("/files/"):])).name
                file = downloads / name
                if not name or not file.is_file():
                    return self.reply(404, b"no such file\n")
                size = file.stat().st_size
                self.send_response(200)
                self.send_header("Content-Type", "application/octet-stream")
                self.send_header("Content-Length", str(size))
                self.send_header("Content-Disposition", "attachment; filename*=UTF-8''" + quote(name))
                self.end_headers()
                if self.command != "HEAD":
                    with open(file, "rb") as f:
                        while chunk := f.read(1 << 20):
                            self.wfile.write(chunk)
                return
            self.reply(404, b"not found\n")

        def do_DELETE(self):
            if self.path.split("?", 1)[0] != "/mcp":
                return self.reply(404, b"not found\n")
            if not self.allowed():
                return
            with lock:
                sessions.pop(self.headers.get("Mcp-Session-Id", ""), None)
            self.reply(200)

        def do_POST(self):
            if self.path.split("?", 1)[0] != "/mcp":
                return self.reply(404, b"not found\n")
            if not self.allowed():
                return
            size = int(self.headers.get("Content-Length") or 0)
            if size <= 0 or size > MAX_BODY:
                return self.reply(413 if size > MAX_BODY else 400, b"bad request size\n")
            try:
                msg = json.loads(self.rfile.read(size))
            except ValueError:
                body = json.dumps({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}})
                return self.reply(400, body.encode(), "application/json")
            items = msg if isinstance(msg, list) else [msg]
            sid = self.headers.get("Mcp-Session-Id", "")
            headers = {}
            if any(isinstance(i, dict) and i.get("method") == "initialize" for i in items):
                sid = uuid.uuid4().hex
                headers["Mcp-Session-Id"] = sid
            with lock:   # an unknown id after a host restart: start it again instead of refusing
                ctx = sessions.setdefault(sid, {"app": "?", "sid": sid})
            answers = [a for a in (answer(i, ctx) for i in items if isinstance(i, dict)) if a]
            if not answers:
                return self.reply(202, headers=headers)
            out = answers if isinstance(msg, list) else answers[0]
            self.reply(200, json.dumps(out, ensure_ascii=False).encode(), "application/json", headers)

    port = int(os.environ.get("PORT", "10000"))
    host = os.environ.get("TELEGRAM_MCP_HOST", "0.0.0.0")
    class Server(ThreadingHTTPServer):
        def handle_error(self, request, client_address):     # an app hung up mid-reply: nothing to do
            if not isinstance(sys.exc_info()[1], (BrokenPipeError, ConnectionResetError, TimeoutError)):
                super().handle_error(request, client_address)

    server = Server((host, port), Handler)
    server.daemon_threads = True
    print(f"telegram-mcp: listening on {host}:{port}", file=sys.stderr, flush=True)
    server.serve_forever()
