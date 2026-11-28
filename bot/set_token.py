#!/usr/bin/env python3
"""Save your bot's token once. Run it yourself in a terminal:

    python set_token.py

1. In Telegram, open @BotFather, send /newbot, and follow its questions.
2. Paste the token it gives you here (hidden while you type).
3. Send /start to your new bot, so it can message you back.
The token stays in ~/.telegram-mcp/bot.json, readable only by you.
"""

import getpass
import json
import os
import re
import sys
import time
import urllib.request
from pathlib import Path

HOME = Path(os.environ.get("TELEGRAM_MCP_HOME", Path.home() / ".telegram-mcp"))


def api(token: str, method: str, params: dict | None = None):
    req = urllib.request.Request(f"https://api.telegram.org/bot{token}/{method}",
                                 data=json.dumps(params or {}).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())["result"]


def main() -> int:
    token = getpass.getpass("Bot token from @BotFather (hidden): ").strip()
    if not re.fullmatch(r"\d{5,}:[A-Za-z0-9_-]{30,}", token):
        print("That does not look like a bot token (numbers, a colon, then a long code).")
        return 1
    try:
        me = api(token, "getMe")
    except Exception:
        print("Telegram did not accept this token. Copy it again from @BotFather.")
        return 1
    print(f"Token works for @{me['username']}.")
    print(f"Now open https://t.me/{me['username']} and press Start (or send /start). Waiting up to 2 minutes...")
    owner = None
    deadline = time.time() + 120
    while time.time() < deadline and owner is None:
        for u in api(token, "getUpdates", {"timeout": 10, "allowed_updates": ["message"]}):
            msg = u.get("message") or {}
            if (msg.get("text") or "").startswith("/start") and msg.get("chat", {}).get("type") == "private":
                owner = msg["chat"]["id"]
    HOME.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(HOME, 0o700)
    except OSError:
        pass
    fd = os.open(HOME / "bot.json", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump({"token": token, "username": me["username"], "owner_chat_id": owner}, f)
    print("Saved." + (" Your chat with the bot is linked." if owner else
                      " No /start arrived; run this again later to link your chat."))
    print("If the token ever leaks: @BotFather > /revoke gives a new one.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
