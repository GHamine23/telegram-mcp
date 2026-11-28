#!/usr/bin/env python3
"""Telegram as a tool for AI assistants: a Telegram bot with the whole Bot API.

A local stdio MCP server for Claude Code, the Claude app (desktop) and Google
Antigravity, using only Python's standard library. The assistant starts it
when a conversation begins and stops it when the conversation ends.

No fixed list of commands:
  bot_api    call any Bot API method (https://core.telegram.org/bots/api)
  updates    read what reached the bot since the last read
  download   save a file someone sent the bot

Setup: run set_token.py once in a terminal. It keeps the token in
~/.telegram-mcp/bot.json, readable only by you.
"""

import json
import mimetypes
import os
import re
import sys
import threading
import traceback
import urllib.error
import urllib.request
import uuid
from pathlib import Path

HOME = Path(os.environ.get("TELEGRAM_MCP_HOME", Path.home() / ".telegram-mcp"))
BOT_FILE = HOME / "bot.json"
OFFSET_FILE = HOME / "bot-offset"
DOWNLOADS = Path(os.environ.get("TELEGRAM_MCP_DOWNLOADS", Path.home() / "Downloads/telegram"))
MAX_TEXT = 25000
PROTOCOLS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
OUT = sys.stdout.buffer
TOKEN_RE = re.compile(r"\d{5,}:[A-Za-z0-9_-]{30,}")


def settings() -> dict:
    try:
        return json.loads(BOT_FILE.read_text())
    except (OSError, ValueError):
        raise RuntimeError("no bot token yet: run set_token.py in a terminal")


def hide(text: str) -> str:
    return TOKEN_RE.sub("<token>", str(text))


def cut(text: str, limit: int = MAX_TEXT) -> str:
    return text if len(text) <= limit else text[:limit] + f"\n…(cut at {limit} of {len(text)} characters)"


def multipart(fields: dict, files: dict):
    boundary = uuid.uuid4().hex
    body = bytearray()
    for k, v in fields.items():
        body += f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n".encode()
        body += (v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)).encode() + b"\r\n"
    for k, path in files.items():
        name = Path(path).name
        kind = mimetypes.guess_type(name)[0] or "application/octet-stream"
        body += (f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"; filename=\"{name}\"\r\n"
                 f"Content-Type: {kind}\r\n\r\n").encode()
        body += Path(path).read_bytes() + b"\r\n"
    body += f"--{boundary}--\r\n".encode()
    return bytes(body), f"multipart/form-data; boundary={boundary}"


def call(method: str, params: dict | None = None, timeout: int = 120):
    """Any Bot API method. A parameter {"_file": "/path"} uploads that file."""
    if not re.fullmatch(r"[A-Za-z]{2,64}", method or ""):
        raise ValueError("method is a Bot API method name such as sendMessage")
    token = settings()["token"]
    params = dict(params or {})
    files = {}
    for k, v in list(params.items()):
        if isinstance(v, dict) and "_file" in v:
            files[k] = str(Path(str(v["_file"])).expanduser())
            params.pop(k)
    url = f"https://api.telegram.org/bot{token}/{method}"
    if files:
        data, kind = multipart(params, files)
    else:
        data, kind = json.dumps(params, ensure_ascii=False).encode(), "application/json"
    req = urllib.request.Request(url, data=data, headers={"Content-Type": kind})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            answer = json.loads(r.read())
    except urllib.error.HTTPError as e:
        answer = json.loads(e.read() or b"{}") if e.headers.get("Content-Type", "").startswith("application/json") else {}
        raise RuntimeError(hide(f"Telegram said {e.code}: {answer.get('description', e.reason)}"))
    if not answer.get("ok"):
        raise RuntimeError(hide(f"Telegram said: {answer.get('description')}"))
    return answer["result"]


def updates(limit: int = 50) -> str:
    try:
        offset = int(OFFSET_FILE.read_text())
    except (OSError, ValueError):
        offset = 0
    got = call("getUpdates", {"offset": offset, "limit": max(1, min(int(limit or 50), 100)), "timeout": 0})
    if got:
        fd = os.open(OFFSET_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        os.write(fd, str(got[-1]["update_id"] + 1).encode())
        os.close(fd)
    if not got:
        return "No new updates. (Telegram keeps unread updates for 24 hours; a bot never sees older history.)"
    return json.dumps(got, ensure_ascii=False)


def download(file_id: str, folder: str = "") -> str:
    info = call("getFile", {"file_id": file_id})
    path = info.get("file_path")
    if not path:
        raise RuntimeError("Telegram gave no file path (bots can download files up to 20 MB)")
    target_dir = Path(folder).expanduser() if folder else DOWNLOADS
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / Path(path).name
    url = f"https://api.telegram.org/file/bot{settings()['token']}/{path}"
    with urllib.request.urlopen(url, timeout=600) as r, open(target, "wb") as f:
        while chunk := r.read(1 << 20):
            f.write(chunk)
    return f"saved {target} ({target.stat().st_size} bytes)"


def owner_chat():
    try:
        return settings().get("owner_chat_id")
    except RuntimeError:
        return None


INSTRUCTIONS = """\
This server is your way into Telegram through a bot, with the whole Bot API.
- Whenever a request touches what reached the bot or what the bot should send, use these tools at once.
- A bot is limited by Telegram: it cannot read chat history, cannot message anyone who has not started
it, cannot join channels by itself, sees other bots only when both enabled Bot-to-Bot Communication
Mode in @BotFather, and downloads files only up to 20 MB (uploads up to 50 MB). It cannot schedule messages.
- The owner's chat with the bot: {owner}. Send them things with bot_api sendMessage / sendDocument.
- Before anything public (posting to a group or channel the bot admins), say what you are about to do
unless the user already asked for exactly that."""

TOOLS = [
    {"name": "bot_api",
     "description": ("Call any Telegram Bot API method (sendMessage, sendPhoto, sendDocument, editMessageText, "
                     "setMyCommands, createChatInviteLink, getChat, ... see core.telegram.org/bots/api). "
                     "params: JSON. Upload a file with {\"_file\": \"/path\"} as the parameter's value."),
     "inputSchema": {"type": "object", "properties": {"method": {"type": "string"},
                                                      "params": {"type": "object", "default": {}}},
                     "required": ["method"]}},
    {"name": "updates",
     "description": ("Read the messages, files and button presses that reached the bot since the last read "
                     "(Telegram keeps them 24 hours). Each read moves past what it returned."),
     "inputSchema": {"type": "object", "properties": {"limit": {"type": "integer", "default": 50}}}},
    {"name": "download",
     "description": "Save a file sent to the bot (by its file_id, from updates) to ~/Downloads/telegram or a folder.",
     "inputSchema": {"type": "object", "properties": {"file_id": {"type": "string"},
                                                      "folder": {"type": "string", "default": ""}},
                     "required": ["file_id"]}},
]


def run_tool(name: str, args: dict) -> str:
    if name == "bot_api":
        return json.dumps(call(str(args.get("method", "")), args.get("params") or {}), ensure_ascii=False)
    if name == "updates":
        return updates(args.get("limit", 50))
    if name == "download":
        return download(str(args.get("file_id", "")), str(args.get("folder") or ""))
    raise ValueError(f"unknown tool {name}")


lock = threading.Lock()


def send(msg: dict) -> None:
    with lock:
        OUT.write((json.dumps(msg, ensure_ascii=False) + "\n").encode())
        OUT.flush()


def handle_call(msg_id, params: dict) -> None:
    args = params.get("arguments") if isinstance(params.get("arguments"), dict) else {}
    try:
        text, error = cut(run_tool(str(params.get("name")), args)), False
    except Exception as exc:
        text, error = hide(f"{type(exc).__name__}: {exc}\n" + "".join(traceback.format_exc().splitlines(True)[-3:])), True
    send({"jsonrpc": "2.0", "id": msg_id, "result": {"content": [{"type": "text", "text": text}], "isError": error}})


def handle(msg: dict) -> None:
    method, msg_id = msg.get("method"), msg.get("id")
    params = msg.get("params") if isinstance(msg.get("params"), dict) else {}
    if "id" not in msg or not isinstance(method, str):
        return
    if method == "initialize":
        asked = params.get("protocolVersion")
        send({"jsonrpc": "2.0", "id": msg_id, "result": {
            "protocolVersion": asked if asked in PROTOCOLS else PROTOCOLS[0],
            "capabilities": {"tools": {}}, "serverInfo": {"name": "telegram-mcp-bot", "version": "1.0"},
            "instructions": INSTRUCTIONS.format(owner=owner_chat() or "not set")}})
    elif method == "ping":
        send({"jsonrpc": "2.0", "id": msg_id, "result": {}})
    elif method == "tools/list":
        send({"jsonrpc": "2.0", "id": msg_id, "result": {"tools": TOOLS}})
    elif method == "tools/call":
        threading.Thread(target=handle_call, args=(msg_id, params), daemon=True).start()
    elif method in ("prompts/list", "resources/list", "resources/templates/list"):
        key = {"prompts/list": "prompts", "resources/list": "resources"}.get(method, "resourceTemplates")
        send({"jsonrpc": "2.0", "id": msg_id, "result": {key: []}})
    else:
        send({"jsonrpc": "2.0", "id": msg_id, "error": {"code": -32601, "message": "Method not found"}})


def main() -> None:
    sys.stdout = sys.stderr
    for line in sys.stdin.buffer:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            continue
        for item in msg if isinstance(msg, list) else [msg]:
            if isinstance(item, dict):
                handle(item)


if __name__ == "__main__":
    main()
