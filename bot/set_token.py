#!/usr/bin/env python3
"""Save your bot's token. Run it through setup.py, in your own terminal.

The token stays in ~/.telegram-mcp/bot.json, readable only by you. Nothing
typed here goes to any AI conversation.
"""

import getpass
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

HOME = Path(os.environ.get("TELEGRAM_MCP_HOME", Path.home() / ".telegram-mcp"))


def api(token, method, params=None):
    req = urllib.request.Request(f"https://api.telegram.org/bot{token}/{method}",
                                 data=json.dumps(params or {}).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())["result"]


def problem(text):
    print(f"\n  ✖ {text}")
    return 1


def main():
    print("\n  STEP 1 of 2   Your bot's token")
    print("  In Telegram open @BotFather, send /newbot, answer its questions, copy the token.")
    while True:
        token = getpass.getpass("  Token (hidden while you paste): ").strip()
        if not re.fullmatch(r"\d{5,}:[A-Za-z0-9_-]{30,}", token):
            print("  ✖ This is not a full token (numbers, a colon, then a long code). Copy it again.")
            continue
        try:
            me = api(token, "getMe")
            break
        except urllib.error.HTTPError:
            print("  ✖ Telegram refused this token. Copy it again from @BotFather.")
        except OSError:
            return problem("No connection to Telegram. Check your internet (or VPN) and start over.")
    print(f"  ✔ the token works: @{me['username']}")
    print("\n  STEP 2 of 2   Let the bot write to you")
    print(f"  Open  https://t.me/{me['username']}  and press Start. Waiting up to 2 minutes ...")
    owner, seen, offset, deadline = None, set(), 0, time.time() + 120
    try:
        while time.time() < deadline and owner is None:
            for u in api(token, "getUpdates", {"timeout": 10, "offset": offset, "allowed_updates": ["message"]}):
                offset = u["update_id"] + 1
                msg = u.get("message") or {}
                chat = msg.get("chat") or {}
                if (msg.get("text") or "").startswith("/start") and chat.get("type") == "private" and chat["id"] not in seen:
                    seen.add(chat["id"])
                    who = f"{chat.get('first_name', '')} @{chat.get('username', '-')}"
                    if input(f"  Is this you?  {who}  (y/n): ").strip().lower() in ("y", "yes"):
                        owner = chat["id"]
                        break
    except urllib.error.HTTPError as exc:
        return problem("This bot is already used by another program (webhook). Use a new bot."
                       if exc.code == 409 else f"Telegram answered with error {exc.code}. Start over.")
    except OSError:
        return problem("The connection dropped. Start over.")
    HOME.mkdir(parents=True, exist_ok=True)
    os.chmod(HOME, 0o700)
    fd = os.open(HOME / "bot.json", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump({"token": token, "username": me["username"], "owner_chat_id": owner}, f)
    print("  ✔ saved" + (", and the bot can write to you" if owner else
                         ". Nobody pressed Start, so the bot cannot write to you yet (run this again later)"))
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.exit(main())
    except (KeyboardInterrupt, EOFError):
        sys.exit(problem("stopped before finishing. Nothing is linked."))
