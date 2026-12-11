#!/usr/bin/env python3
"""Telegram MCP setup. Plain Python, no packages needed to start it.

    python3 setup.py                      guided: explains, asks, then does everything
    python3 setup.py install account      prepare files only (account, bot or both)
    python3 setup.py login account        sign in, then link and test automatically
    python3 setup.py connect account      find your assistants, ask about each, link it
                                          (or name them: connect account claude-code,claude-app,antigravity)
    python3 setup.py status               what is done and what is missing
    python3 setup.py disconnect           unlink from every app (keeps your login)
    python3 setup.py remote account       optional: prepare access from the internet
    python3 setup.py serve account        optional: run the internet version
    python3 setup.py render               optional: a new login for a Render server (render.yaml)
"""

import json
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

USER = Path.home()
HOME = Path(os.environ.get("TELEGRAM_MCP_HOME", USER / ".telegram-mcp"))
APP = HOME / "app"
HERE = Path(__file__).resolve().parent
WIN = os.name == "nt"
PY = HOME / "venv" / ("Scripts/python.exe" if WIN else "bin/python")
NAMES = {"account": "telegram-mcp", "bot": "telegram-mcp-bot"}
SECRET = {"account": "account.session", "bot": "bot.json"}

for stream in (sys.stdout, sys.stderr):
    try:
        stream.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass
COLOR = sys.stdout.isatty() and not os.environ.get("NO_COLOR")
if WIN and COLOR:
    os.system("")                     # turns on colours in the Windows console


def paint(code, text):
    return f"\033[{code}m{text}\033[0m" if COLOR else text


def title(text):
    print("\n" + paint("1;36", f"== {text} =="), flush=True)


def ok(text):
    print(paint("1;32", "  ✔ DONE    ") + text, flush=True)


def skip(text):
    print(paint("33", "  ○ SKIPPED ") + text, flush=True)


def bad(text, fix=""):
    print(paint("1;31", "  ✖ FAILED  ") + text, flush=True)
    if fix:
        print(paint("33", "    → FIX:  ") + fix, flush=True)


def kinds(path):
    return ["account", "bot"] if path == "both" else [path]


def command(action, path=""):
    return f'{"py" if WIN else "python3"} "{APP / "setup.py"}" {action} {path}'.strip()


# ---------------------------------------------------------------- install

def install(path):
    title("1. Prepare the files")
    if sys.version_info < (3, 10):
        bad(f"Python {sys.version.split()[0]} is too old", "install Python 3.10 or newer: https://www.python.org/downloads/")
        return False
    ok(f"Python {sys.version.split()[0]}")
    try:
        HOME.mkdir(parents=True, exist_ok=True)
        os.chmod(HOME, 0o700)
        APP.mkdir(exist_ok=True)
        if HERE != APP.resolve():
            for k in kinds(path):
                if not (HERE / k / "server.py").is_file():
                    bad(f"this download has no '{k}' part", "download the complete package")
                    return False
            for k in ("account", "bot"):
                if (HERE / k).is_dir():
                    shutil.copytree(HERE / k, APP / k, dirs_exist_ok=True,
                                    ignore=shutil.ignore_patterns("__pycache__"))
            shutil.copy2(HERE / "setup.py", APP / "setup.py")
        ok(f"files are in {APP}")
        if not PY.is_file():
            run = subprocess.run([sys.executable, "-m", "venv", str(HOME / "venv")], capture_output=True, text=True)
            if run.returncode:
                bad("could not create the private Python environment",
                    "on Debian or Ubuntu run: sudo apt install python3-venv   then try again")
                return False
        ok("private Python environment")
    except OSError as exc:
        bad(f"could not write to {HOME}: {exc.strerror}", "check the free space and permissions of your home folder")
        return False
    if "account" in kinds(path) and not pip("telethon"):
        return False
    return True


def pip(package):
    print(f"    installing {package} ...", flush=True)
    run = subprocess.run([str(PY), "-m", "pip", "install", "-q", "--disable-pip-version-check", package],
                         capture_output=True, text=True)
    if run.returncode:
        bad(f"could not install {package}", "check your internet connection, then run the same command again")
        return False
    ok(package)
    return True


# ---------------------------------------------------------------- link

def desktop_dir():
    if WIN:
        return Path(os.environ.get("APPDATA", USER / "AppData/Roaming")) / "Claude"
    if sys.platform == "darwin":
        return USER / "Library/Application Support/Claude"
    return Path(os.environ.get("XDG_CONFIG_HOME", USER / ".config")) / "Claude"


def json_targets():
    """(short name, app, is it on this computer, its settings file)"""
    gem = USER / ".gemini"
    antigravity = any((gem / d).is_dir() for d in ("antigravity", "antigravity-cli")) or \
        bool(shutil.which("agy") or shutil.which("antigravity"))
    return [("claude-app", "Claude app", desktop_dir().is_dir(), desktop_dir() / "claude_desktop_config.json"),
            ("antigravity", "Antigravity", antigravity, gem / "config/mcp_config.json")]


def choose_apps(wanted):
    """Only what is on this computer, and only what the person says yes to."""
    found = ([("claude-code", "Claude Code")] if claude_cli() else []) + \
            [(key, app) for key, app, here, _f in json_targets() if here]
    if wanted:
        return [key for key, _app in found if key in wanted.split(",")]
    if not found:
        return []
    print("  Found on this computer: " + ", ".join(app for _k, app in found))
    if not sys.stdin.isatty():
        bad("which ones to link?", "add them at the end, for example: claude-code,claude-app")
        return None
    return [key for key, app in found
            if input(f"  Link {app}? (y/n, Enter = yes): ").strip().lower() in ("", "y", "yes")]


def entry(kind):
    return {"command": str(PY), "args": [str(APP / kind / "server.py")]}


def edit_config(file, change):
    """Change one JSON settings file. A copy of the old file stays beside it."""
    text = file.read_text(encoding="utf-8") if file.exists() else ""
    data = json.loads(text) if text.strip() else {}
    if not isinstance(data, dict) or not isinstance(data.get("mcpServers", {}), dict):
        raise ValueError("unexpected shape")
    before = json.dumps(data)
    change(data)
    if json.dumps(data) == before:
        return
    file.parent.mkdir(parents=True, exist_ok=True)
    real = file.resolve()             # follow a link instead of replacing it
    if real.exists():
        shutil.copy2(real, real.with_name(real.name + ".before-telegram-mcp"))
    tmp = real.with_name(real.name + ".new")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    if real.exists():
        shutil.copymode(real, tmp)
    os.replace(tmp, real)


def claude_cli():
    found = shutil.which("claude")
    if found:
        return found
    local = USER / ".local/bin" / ("claude.exe" if WIN else "claude")
    return str(local) if local.is_file() else None


def cli(*args):
    return subprocess.run([claude_cli(), "mcp", *args], capture_output=True, text=True, timeout=90,
                          stdin=subprocess.DEVNULL)


def connect(path, wanted=""):
    title("3. Link to your assistants")
    linked, failed = [], False
    chosen = choose_apps(wanted)
    if chosen is None:
        return False
    if not chosen:
        bad("no assistant was linked", "install or choose Claude Code, the Claude app or Antigravity, then run: "
            + command("connect", path))
        return False
    if "claude-code" in chosen:
        try:
            for k in kinds(path):
                cli("remove", "--scope", "user", NAMES[k])
                run = cli("add", "--scope", "user", NAMES[k], "--", str(PY), str(APP / k / "server.py"))
                if run.returncode:
                    raise RuntimeError((run.stderr or run.stdout).strip()[:200])
            ok("Claude Code")
            linked.append("Claude Code")
        except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
            failed = True
            bad(f"Claude Code: {exc}", "open Claude Code once, then run: " + command("connect", path))
    for key, app, _here, file in json_targets():
        if key not in chosen:
            continue
        try:
            edit_config(file, lambda d: d.setdefault("mcpServers", {}).update({NAMES[k]: entry(k) for k in kinds(path)}))
            ok(app)
            linked.append(app)
        except (OSError, ValueError):
            failed = True
            bad(f"{app}: its settings file could not be changed, so it was left as it is", f"check this file: {file}")
    return bool(linked) and not failed


def disconnect():
    title("Unlink")
    good = True
    if claude_cli():
        for name in NAMES.values():
            cli("remove", "--scope", "user", name)
        ok("Claude Code")
    for _key, app, _here, file in json_targets():
        if file.exists():
            try:
                edit_config(file, lambda d: [d.get("mcpServers", {}).pop(n, None) for n in NAMES.values()])
                ok(app)
            except (OSError, ValueError):
                good = False
                bad(f"{app}: could not change its settings", str(file))
    print(f"  Your login is still in {HOME}. To end it: Telegram > Settings > Devices.")
    return good


# ---------------------------------------------------------------- test

def ask_server(kind, calls, seconds=60):
    """Start the server as an assistant would, and return the answers."""
    proc = subprocess.Popen([str(PY), str(APP / kind / "server.py")], stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    timer = threading.Timer(seconds, proc.kill)
    timer.start()
    try:
        answers = []
        for i, (method, params) in enumerate(calls):
            proc.stdin.write((json.dumps({"jsonrpc": "2.0", "id": i, "method": method, "params": params}) + "\n").encode())
            proc.stdin.flush()
            answers.append(json.loads(proc.stdout.readline())["result"])
        return answers
    finally:
        timer.cancel()
        proc.stdin.close()
        try:
            proc.wait(10)
        except subprocess.TimeoutExpired:
            proc.kill()


def works(kind):
    call = ({"name": "run", "arguments": {"code": "(await client.get_me()) is not None"}} if kind == "account"
            else {"name": "bot_api", "arguments": {"method": "getMe"}})
    try:
        answers = ask_server(kind, [("initialize", {"protocolVersion": "2025-06-18",
                                                    "clientInfo": {"name": "setup"}}), ("tools/call", call)])
        return not answers[1]["isError"], answers[1]["content"][0]["text"].splitlines()[0]
    except (OSError, ValueError, KeyError, IndexError):
        return False, "the tool did not answer"


def test(path):
    title("4. Test")
    good = True
    for k in kinds(path):
        passed, why = works(k)
        if passed:
            ok(f"the {k} tool reached Telegram")
        else:
            good = False
            bad(f"the {k} tool: {why}", "sign in again: " + command("login", k))
    return good


# ---------------------------------------------------------------- sign in

def login(path, wanted=""):
    title("2. Sign in to Telegram")
    for k in kinds(path):
        if not PY.is_file() or not (APP / k).is_dir():
            bad("the files are not prepared yet", "run first: " + command("install", path))
            return False
        if not sys.stdin.isatty():
            bad("sign-in needs your own terminal window", "open a terminal and run: " + command("login", path))
            return False
        script = "login.py" if k == "account" else "set_token.py"
        if subprocess.run([str(PY), str(APP / k / script)]).returncode:
            bad(f"{k} sign-in was not completed", "read the line above, then run: " + command("login", path))
            return False
        ok(f"{k} signed in")
    linked = connect(path, wanted)
    tested = test(path)
    finish(linked and tested, path)
    return linked and tested


def finish(good, path):
    print()
    if not good:
        print(paint("1;31", "  ✖ NOT FINISHED. Read the red lines above and follow each FIX."))
        return
    print(paint("1;32", "  ✔ ALL DONE. Telegram is now a tool for your assistant."))
    print("  1. If you linked the Claude app or Antigravity: close it completely, then open it again.")
    print("  2. In a new conversation write:  Send me a test message on Telegram.")
    print("  3. When it asks for permission, allow it for this tool.")
    print("\n  Optional: use it with this computer off (read the risks first):")
    print("     " + command("remote", path))


def status():
    title("Status")
    good = True
    if PY.is_file():
        ok("files prepared")
    else:
        good = False
        bad("files not prepared", "run the guided setup: python3 setup.py")
    for k in ("account", "bot"):
        if (HOME / SECRET[k]).exists() and PY.is_file():
            passed, why = works(k)
            if passed:
                ok(f"{k}: signed in and reaching Telegram")
            else:
                good = False
                bad(f"{k}: {why}", command("login", k))
        else:
            skip(f"{k}: not signed in")
    for _key, app, _here, file in json_targets():
        try:
            names = json.loads(file.read_text(encoding="utf-8")).get("mcpServers", {}) if file.exists() else {}
        except (OSError, ValueError, AttributeError):
            names = {}
        found = [n for n in NAMES.values() if n in names]
        (ok if found else skip)(f"{app}: " + (", ".join(found) if found else "not linked"))
    if claude_cli():
        found = [n for n in NAMES.values() if cli("get", n).returncode == 0]
        (ok if found else skip)("Claude Code: " + (", ".join(found) if found else "not linked"))
    return good


# ---------------------------------------------------------------- internet (optional)

RISKS = """
  Read this before you continue. This is optional.

   ! Your Telegram login will be used by a program that is reachable from the internet.
   ! Anyone who gets the access key controls that Telegram account: reads, sends, deletes.
   ! The account tool can also run programs on the machine it runs on.
   ! Text in channels can try to trick your assistant into doing things.

  Use a separate Telegram account, a separate server (not your own computer), and HTTPS.

  Safer, and needs none of this:
   - keep the Claude app open on your computer, and use it from your phone
   - use Claude Code Remote Control
"""


def remote(path):
    if path == "both":
        bad("choose one: account or bot", command("remote", "bot"))
        return False
    title("Optional: access from the internet")
    print(paint("33", RISKS))
    if not sys.stdin.isatty():
        bad("this needs your own decision in a terminal", "open a terminal and run: " + command("remote", path))
        return False
    if input("  Type  I ACCEPT  to continue, or press Enter to stop: ").strip() != "I ACCEPT":
        skip("nothing was changed")
        return True
    if not PY.is_file() or not pip("mcp-proxy"):
        return False
    token_file = HOME / "remote-key"
    if not token_file.exists():
        import secrets
        fd = os.open(token_file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(secrets.token_urlsafe(48))
    ok(f"access key saved in {token_file} (do not share it)")
    print("\n  Next, on that server:")
    print("   1. Start it:          " + command("serve", path))
    print("   2. Put HTTPS in front: point a reverse proxy (for example Caddy) to 127.0.0.1:8765")
    print("   3. Link your assistant to  https://YOUR-DOMAIN/mcp  with the header")
    print("      Authorization: Bearer (the text inside the access key file)")
    print("\n  To shut it off: stop the program, delete the access key file,")
    print("  and end the session in Telegram > Settings > Devices.")
    return True


def serve(path):
    token_file = HOME / "remote-key"
    if path == "both" or not token_file.exists():
        bad("not prepared for the internet", command("remote", "account" if path == "both" else path))
        return False
    env = dict(os.environ, MCP_PROXY_AUTH_TOKEN=token_file.read_text().strip())
    proxy = PY.parent / ("mcp-proxy.exe" if WIN else "mcp-proxy")
    print("Running on 127.0.0.1:8765. Press Ctrl+C to stop.", flush=True)
    return subprocess.run([str(proxy), "--host", "127.0.0.1", "--port", "8765", "--",
                           str(PY), str(APP / path / "server.py")], env=env).returncode == 0


# ---------------------------------------------------------------- guided

INTRO = """
  Telegram MCP lets your AI assistant use Telegram when you ask it to.
  It is a tool. It does not run by itself and does not reply to people by itself.

   1) ACCOUNT   a normal Telegram account (best: a second one made for the assistant)
                reads old messages and channels, joins, uses other bots, schedules
                reminders, files up to 2 GB. Needs a phone number.
                If its login file leaks, the whole account leaks.

   2) BOT       a bot you create in one minute. No phone number.
                sends to you, receives what people send to it, files up to 20-50 MB.
                Cannot read old messages, cannot schedule. A leak affects the bot only.

   3) BOTH      the account for your own work, the bot for other people to write to.

  ! SECURITY: for ACCOUNT, use a separate Telegram account on another number,
    not your personal one. Add it only to the chats it needs.

  Nothing is installed or linked until you choose.
"""


def guided():
    title("Telegram MCP")
    print(INTRO)
    if not sys.stdin.isatty():
        bad("the guided setup needs a terminal window")
        return False
    path = {"1": "account", "2": "bot", "3": "both"}.get(input("  Choose 1, 2 or 3 (Enter = stop): ").strip())
    if not path:
        skip("nothing was changed")
        return True
    return install(path) and login(path)


def main():
    args = sys.argv[1:]
    action, path, apps = (args + ["", "", ""])[:3]
    actions = {"install": install, "login": login, "connect": connect, "test": test, "remote": remote, "serve": serve}
    try:
        if not action:
            good = guided()
        elif action == "status":
            good = status()
        elif action == "disconnect":
            good = disconnect()
        elif action == "render":
            good = install("account") and subprocess.run([str(PY), str(APP / "account" / "login.py"), "--render"]).returncode == 0
        elif action in actions and path in ("account", "bot", "both"):
            good = actions[action](path, apps) if action in ("login", "connect") else actions[action](path)
        else:
            print(__doc__)
            good = False
    except (KeyboardInterrupt, EOFError):
        print()
        skip("stopped by you. You can run the same command again.")
        good = False
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
