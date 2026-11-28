#!/usr/bin/env python3
"""Telegram as a tool for AI assistants: a user account with the whole Telegram API.

A local stdio MCP server for Claude Code, the Claude app (desktop) and Google
Antigravity. The assistant starts it when a conversation begins and stops it
when the conversation ends. Nothing runs in the background in between.

There is no fixed list of commands. The tools give the whole Telegram API:
  api_search   find any method or type in the Telegram API (Telethon's layer)
  api_call     call any method with JSON parameters
  run          run Python with the logged-in client, for anything longer
  transcribe   audio or video to text on this computer (optional, free)

Setup: run login.py once in a terminal (it asks for your API keys, phone
number and code, and keeps them in ~/.telegram-mcp). Use a separate account
made for the assistant when you can: the session file is the whole account.
"""

import ast
import asyncio
import base64
import datetime
import inspect
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import traceback
from pathlib import Path

HOME = Path.home()
SECRETS = Path(os.environ.get("TELEGRAM_MCP_HOME", HOME / ".telegram-mcp"))
SESSION_FILE = SECRETS / "account.session"
API_FILE = SECRETS / "api.json"
OWNER_FILE = SECRETS / "owner.json"          # optional: {"owner": "@your_username"}


def owner():
    """The person the account works for (their own personal account), if set in owner.json."""
    try:
        value = json.loads(OWNER_FILE.read_text())["owner"]
        return int(value) if str(value).lstrip("-").isdigit() else str(value)
    except (OSError, ValueError, KeyError, TypeError):
        return None


DOWNLOADS = Path(os.environ.get("TELEGRAM_MCP_DOWNLOADS", HOME / "Downloads/telegram"))
WHISPER_MODEL = os.environ.get("TELEGRAM_MCP_WHISPER", "large-v3-turbo")   # or small, medium, large-v3
MAX_TEXT = 25000
PROTOCOLS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
OUT = sys.stdout.buffer          # MCP answers go here; scripts get their own print


def cut(text: str, limit: int = MAX_TEXT) -> str:
    if len(text) <= limit:
        return text
    return text[:limit] + f"\n…(cut at {limit} of {len(text)} characters; ask for less: a smaller limit, an offset, or fewer fields)"


def plain(o):
    if isinstance(o, bytes):
        return f"<{len(o)} bytes>"
    if isinstance(o, (datetime.datetime, datetime.date)):
        return o.isoformat()
    if hasattr(o, "to_dict"):
        return o.to_dict()
    return str(o)


def as_text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if hasattr(value, "to_dict"):
        value = value.to_dict()
    elif isinstance(value, (list, tuple)) and value and hasattr(value[0], "to_dict"):
        value = [v.to_dict() if hasattr(v, "to_dict") else v for v in value]
    try:
        return json.dumps(value, ensure_ascii=False, default=plain)
    except (TypeError, ValueError):
        return repr(value)


class Telegram:
    """One logged-in client on its own event loop, in a background thread."""

    def __init__(self):
        self.loop = asyncio.new_event_loop()
        threading.Thread(target=self.loop.run_forever, daemon=True).start()
        self.client = None
        self.copy_dir = None
        self.scope = {}             # variables kept between `run` calls

    def submit(self, coro, timeout):
        return asyncio.run_coroutine_threadsafe(coro, self.loop).result(timeout)

    async def connect(self):
        if self.client is not None and self.client.is_connected():
            return self.client
        from telethon import TelegramClient
        if not SESSION_FILE.exists():
            raise RuntimeError(f"no session file at {SESSION_FILE}")
        keys = json.loads(API_FILE.read_text())
        self.copy_dir = tempfile.mkdtemp(prefix="telegram-mcp-")
        os.chmod(self.copy_dir, 0o700)
        copy = Path(self.copy_dir) / "account.session"
        shutil.copy2(SESSION_FILE, copy)
        self.client = TelegramClient(str(copy), int(keys["api_id"]), str(keys["api_hash"]),
                                     device_model="Telegram MCP (AI assistant)", flood_sleep_threshold=60)
        await self.client.connect()
        if not await self.client.is_user_authorized():
            raise RuntimeError("Telegram no longer accepts the session file: run login.py again")
        DOWNLOADS.mkdir(parents=True, exist_ok=True)
        return self.client

    def close(self):
        try:
            if self.client is not None:
                self.submit(self.client.disconnect(), 10)
        except Exception:
            pass
        if self.copy_dir:
            shutil.rmtree(self.copy_dir, ignore_errors=True)

    # --- api_call -----------------------------------------------------------

    @staticmethod
    def request_class(method: str):
        from telethon.tl import functions
        from telethon.tl.tlobject import TLRequest
        name = (method or "").strip().removeprefix("functions.")
        parts = name.split(".")
        if not parts or not all(p.isidentifier() for p in parts):
            return None
        last = parts[-1][:1].upper() + parts[-1][1:]
        if not last.endswith("Request"):
            last += "Request"
        obj = functions
        for p in parts[:-1]:
            obj = getattr(obj, p, None)
            if obj is None:
                return None
        cls = getattr(obj, last, None)
        return cls if isinstance(cls, type) and issubclass(cls, TLRequest) else None

    async def value(self, v):
        """JSON -> Telethon values. {"_": "TypeName", ...} builds a type,
        {"_upload": "/path"} uploads a file, {"_bytes": "base64"} gives bytes,
        {"_peer": "@name|link|id|me"} gives an input peer. Plain strings for
        peer, user and channel parameters are resolved by Telethon itself."""
        from telethon.tl import types
        from telethon.tl.tlobject import TLObject, TLRequest
        if isinstance(v, list):
            return [await self.value(x) for x in v]
        if not isinstance(v, dict):
            return v
        if "_upload" in v:
            return await self.client.upload_file(str(Path(str(v["_upload"])).expanduser()))
        if "_bytes" in v:
            return base64.b64decode(str(v["_bytes"]))
        if "_peer" in v:
            return await self.client.get_input_entity(v["_peer"])
        if "_" not in v:
            return {k: await self.value(x) for k, x in v.items()}
        cls = types
        for part in str(v["_"]).removeprefix("types.").split("."):
            cls = getattr(cls, part, None) if part.isidentifier() else None
        if not isinstance(cls, type) or not issubclass(cls, TLObject) or issubclass(cls, TLRequest):
            raise ValueError(f"unknown type {str(v['_'])[:80]}: find it with api_search")
        return cls(**{k: await self.value(x) for k, x in v.items() if k != "_"})

    async def api_call(self, method: str, params: dict) -> str:
        cls = self.request_class(method)
        if cls is None:
            raise ValueError(f"unknown method {method!r}: find it with api_search")
        client = await self.connect()
        kwargs = {k: await self.value(x) for k, x in (params or {}).items()}
        try:
            request = cls(**kwargs)
        except TypeError as exc:
            sig = inspect.signature(cls.__init__)
            raise ValueError(f"{exc}. Parameters: {str(sig).replace('self, ', '')}")
        return as_text(await client(request))

    # --- run ----------------------------------------------------------------

    async def run(self, code: str) -> str:
        import telethon
        from telethon import errors, events, functions, types, utils
        client = await self.connect()
        printed = io.StringIO()

        def _print(*args, **kw):
            kw.pop("file", None)
            print(*args, file=printed, **kw)

        scope = self.scope
        scope.update(client=client, telethon=telethon, functions=functions, types=types,
                     events=events, errors=errors, utils=utils, asyncio=asyncio,
                     DOWNLOADS=DOWNLOADS, OWNER=owner(), print=_print, Path=Path, json=json, os=os)
        tree = ast.parse(code, mode="exec")
        if tree.body and isinstance(tree.body[-1], ast.Expr):
            last = tree.body[-1]
            tree.body[-1] = ast.Assign(targets=[ast.Name(id="_result", ctx=ast.Store())], value=last.value)
            ast.fix_missing_locations(tree)
        scope.pop("_result", None)
        compiled = compile(tree, "<run>", "exec", flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)
        outcome = eval(compiled, scope)
        if inspect.iscoroutine(outcome):
            await outcome
        result = scope.pop("_result", None)
        text = printed.getvalue()
        shown = as_text(result)
        return (text + ("\n" if text and shown else "") + shown) or "(done, nothing printed)"


TG = Telegram()


_whisper = {}


def read_audio(src: Path):
    """Any audio or video file -> 16 kHz mono samples, with PyAV (installed with
    faster-whisper). Done here because faster-whisper 1.2.1's own reader fails
    with PyAV 19."""
    import av
    import numpy as np
    parts = []
    with av.open(str(src)) as container:
        resampler = av.AudioResampler(format="s16", layout="mono", rate=16000)
        for frame in container.decode(audio=0):
            parts.extend(f.to_ndarray().reshape(-1) for f in resampler.resample(frame))
        parts.extend(f.to_ndarray().reshape(-1) for f in resampler.resample(None))
    if not parts:
        raise ValueError("no audio in this file")
    return np.concatenate(parts).astype(np.float32) / 32768.0


def transcribe(path: str, language: str = "") -> str:
    """Optional: needs `pip install faster-whisper` in the same environment."""
    src = Path(path).expanduser()
    if not src.is_file():
        raise ValueError(f"no file at {src}")
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        raise RuntimeError("transcription is not installed: pip install faster-whisper (in the tool's environment)")
    if WHISPER_MODEL not in _whisper:
        _whisper[WHISPER_MODEL] = WhisperModel(WHISPER_MODEL, device="auto", compute_type="int8")
    segments, _ = _whisper[WHISPER_MODEL].transcribe(read_audio(src), language=language or None, beam_size=5,
                                                     vad_filter=True)
    return " ".join(s.text.strip() for s in segments if s.text.strip())


def api_search(query: str, limit: int = 25) -> str:
    """Methods and types whose name (or a parameter name) holds every word of the query."""
    from telethon.tl.alltlobjects import LAYER, tlobjects
    from telethon.tl.tlobject import TLRequest
    words = [w.lower() for w in str(query or "").replace(".", " ").split() if w]
    exact = str(query or "").strip().lower()
    rows = []
    for cls in tlobjects.values():
        is_fn = issubclass(cls, TLRequest)
        mod = cls.__module__.rsplit(".", 1)[-1]
        if is_fn:
            short = cls.__name__.removesuffix("Request")
            name = (f"{mod}." if mod != "functions" else "") + short[:1].lower() + short[1:]
        else:
            name = (f"{mod}." if mod != "types" else "") + cls.__name__
        try:
            params = str(inspect.signature(cls.__init__)).replace("(self, ", "(").replace("(self)", "()")
        except (TypeError, ValueError):
            params = "()"
        hay = (name + " " + params).lower()
        if words and not all(w in hay for w in words):
            continue
        score = (0 if name.lower() == exact else 1, 0 if all(w in name.lower() for w in words) else 1,
                 0 if is_fn else 1, len(name))
        rows.append((score, ("method " if is_fn else "type   ") + name + params,
                     cls.SUBCLASS_OF_ID))
    rows.sort()
    groups = {}
    for cls in tlobjects.values():
        if not issubclass(cls, TLRequest):
            groups.setdefault(cls.SUBCLASS_OF_ID, []).append(cls.__name__)
    lines = [f"Telegram API layer {LAYER}: {len(rows)} matches" + (f", first {limit}" if len(rows) > limit else "")]
    for _, line, sub in rows[: max(1, min(int(limit or 25), 200))]:
        lines.append(line)
        if line.startswith("method"):
            lines.append("    returns one of: " + ", ".join(groups.get(sub, ["?"])[:12]))
    return "\n".join(lines)


INSTRUCTIONS = """\
This server is your way into Telegram: a Telegram user account with the whole Telegram API.
- Whenever a request touches Telegram in any way (a chat, channel, group, bot, link, file, voice note,
reminder, call), get the live data with these tools at once. Never answer Telegram questions from
memory or earlier conversations.
- When Telegram could solve what the user needs (send them something, remind them, fetch from a channel
or a bot, collect files), suggest it or use it.
- The owner's own account: {owner} (OWNER in `run`; None if not set). 'me' is this account's own Saved
Messages. Messages the owner sends to this account are in the chat with OWNER.
- Before anything public or hard to undo (posting in a group or channel, deleting, leaving, changing
the profile), say what you are about to do unless the user already asked for exactly that.
Fast path, one `run` call for most jobs:
  latest from the owner: [(m.id, m.date.isoformat(), m.out, m.text, m.file and m.file.name) async for m in client.iter_messages(OWNER, limit=10)]
  download a message's file: await client.download_media(await client.get_messages(OWNER, ids=ID), DOWNLOADS)
  send or remind: await client.send_message(OWNER, text, file=path_or_None, schedule=datetime_or_None)
  a channel: [(m.id, m.date.isoformat(), m.text) async for m in client.iter_messages("@name", limit=20)]
  voice note: download it, then call transcribe on the file.
Use api_search and api_call only for what the friendly client methods do not cover."""

TOOLS = [
    {
        "name": "api_search",
        "description": (
            "Search the whole Telegram API (all methods and types, kept current with Telegram's "
            "layers through Telethon) by words in a name or parameter, e.g. 'forum', 'profile photo', "
            "'schedule', 'InputPeer', 'stories send'. Use it before api_call when you are not sure of "
            "the exact method or its parameters. Prefer Telethon's friendly client methods in `run` "
            "for everyday jobs (send_message, send_file, iter_messages, download_media, conversation)."),
        "inputSchema": {"type": "object", "properties": {
            "query": {"type": "string"}, "limit": {"type": "integer", "default": 25}},
            "required": ["query"]},
    },
    {
        "name": "api_call",
        "description": (
            "Call any Telegram API method on this Telegram user account (a user account, not a bot). "
            "method: 'messages.sendMessage', 'channels.toggleForum', 'photos.uploadProfilePhoto', ... "
            "params: JSON keyword arguments. Peers, users and channels may be given as '@username', "
            "a t.me link, a numeric id or 'me'. Build a type with {\"_\": \"TypeName\", ...fields}, "
            "upload a file with {\"_upload\": \"/path\"}, pass bytes as {\"_bytes\": \"base64\"}. "
            "random_id is filled in for you. Returns the result as JSON."),
        "inputSchema": {"type": "object", "properties": {
            "method": {"type": "string"}, "params": {"type": "object", "default": {}}},
            "required": ["method"]},
    },
    {
        "name": "run",
        "description": (
            "Run async Python with the logged-in Telethon client, for anything that takes more than "
            "one call: reading or searching chats and channels, downloading media and large files, "
            "talking to bots (client.conversation, clicking buttons), sending albums, scheduling "
            "messages of any kind (schedule=datetime: Telegram's servers send them at that time, even "
            "with the computer off; send reminders to OWNER, the owner's personal account; 'me' is this account's own Saved Messages), joining channels, creating groups, "
            "voice calls with pytgcalls, anything Telegram can do. Use await freely. Available: client, "
            "telethon, functions, types, events, errors, utils, asyncio, json, os, Path, and "
            "OWNER (the owner's personal account, or None), DOWNLOADS (~/Downloads/telegram, the default place for downloads unless the user names "
            "another folder). Variables stay between calls in this conversation. print() output and "
            "the value of the last expression are returned."),
        "inputSchema": {"type": "object", "properties": {
            "code": {"type": "string"}, "timeout_seconds": {"type": "integer", "default": 600}},
            "required": ["code"]},
    },
    {
        "name": "transcribe",
        "description": (
            "Turn a voice note, audio or video file on this computer into text with the local "
            "Whisper large-v3-turbo model (free, nothing leaves the computer; needs faster-whisper; the first use downloads the model, about 1.6 GB). Download a "
            "Telegram voice note first with run. language: a code such as 'ar' or 'en', or leave it empty to detect it."),
        "inputSchema": {"type": "object", "properties": {
            "path": {"type": "string"}, "language": {"type": "string", "default": ""}},
            "required": ["path"]},
    },
]


def call_tool(name: str, args: dict) -> str:
    if name == "api_search":
        return api_search(args.get("query", ""), args.get("limit", 25))
    if name == "api_call":
        return TG.submit(TG.api_call(str(args.get("method", "")), args.get("params") or {}), 600)
    if name == "run":
        timeout = max(5, min(int(args.get("timeout_seconds") or 600), 7200))
        return TG.submit(asyncio.wait_for(TG.run(str(args.get("code", ""))), timeout), timeout + 5)
    if name == "transcribe":
        return transcribe(str(args.get("path", "")), str(args.get("language") or ""))
    raise ValueError(f"unknown tool {name}")


write_lock = threading.Lock()


def send(msg: dict) -> None:
    data = (json.dumps(msg, ensure_ascii=False) + "\n").encode()
    with write_lock:
        OUT.write(data)
        OUT.flush()


CALL_LOG = SECRETS / "calls.log"
CLIENT = {"name": "?"}


def log_call(name: str, args: dict, ok: bool, seconds: float) -> None:
    """One line per call: when, which app, which tool, ok or not. No message texts."""
    try:
        what = str(args.get("method", "")) if name == "api_call" else (
            f"{len(str(args.get('code', '')))} chars of code" if name == "run" else "")
        fd = os.open(CALL_LOG, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        line = (f"{datetime.datetime.now().isoformat(timespec='seconds')} {CLIENT['name']} {name} "
                f"{'ok' if ok else 'error'} {seconds:.1f}s {what}\n")
        os.write(fd, line.encode())
        os.close(fd)
    except OSError:
        pass


def handle_call(msg_id, params: dict) -> None:
    import time
    name = params.get("name")
    args = params.get("arguments") if isinstance(params.get("arguments"), dict) else {}
    started = time.monotonic()
    try:
        text, error = cut(call_tool(str(name), args)), False
    except Exception as exc:   # the error goes back to the model, which can correct itself
        tb = traceback.format_exception(type(exc), exc, exc.__traceback__)
        text, error = cut(f"{type(exc).__name__}: {exc}\n" + "".join(tb[-3:]), 6000), True
    log_call(str(name), args, not error, time.monotonic() - started)
    send({"jsonrpc": "2.0", "id": msg_id, "result": {"content": [{"type": "text", "text": text}], "isError": error}})


def handle(msg: dict) -> None:
    method, msg_id = msg.get("method"), msg.get("id")
    params = msg.get("params") if isinstance(msg.get("params"), dict) else {}
    if "id" not in msg or not isinstance(method, str):
        return
    if method == "initialize":
        info = params.get("clientInfo") if isinstance(params.get("clientInfo"), dict) else {}
        CLIENT["name"] = str(info.get("name", "?")).replace(" ", "_")[:40]
        asked = params.get("protocolVersion")
        result = {"protocolVersion": asked if asked in PROTOCOLS else PROTOCOLS[0],
                  "capabilities": {"tools": {}},
                  "serverInfo": {"name": "telegram-mcp", "version": "1.0"},
                  "instructions": INSTRUCTIONS.format(owner=owner() or "not set")}
        send({"jsonrpc": "2.0", "id": msg_id, "result": result})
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
    sys.stdout = sys.stderr          # nothing but MCP answers may reach the real stdout
    try:
        for line in sys.stdin.buffer:
            line = line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except ValueError:
                send({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}})
                continue
            for item in msg if isinstance(msg, list) else [msg]:
                if isinstance(item, dict):
                    handle(item)
    finally:
        TG.close()


if __name__ == "__main__":
    main()
