#!/usr/bin/env python3
"""Log the Telegram account in once. Run it yourself in a terminal:

    python login.py

It asks for your api_id and api_hash (from https://my.telegram.org), then your
phone number, the code Telegram sends you, and your two-step password if you
have one. Nothing you type here goes to any AI conversation.

It saves, in ~/.telegram-mcp (readable only by you):
    api.json         your api_id and api_hash
    account.session  the login itself: whoever has this file controls the account
    owner.json       optional: your personal account, so the assistant can reach you
"""

import asyncio
import getpass
import json
import os
import sys
from pathlib import Path

HOME = Path(os.environ.get("TELEGRAM_MCP_HOME", Path.home() / ".telegram-mcp"))


def private_write(path: Path, data: dict) -> None:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(data, f)


async def main() -> int:
    try:
        from telethon import TelegramClient
    except ImportError:
        print("Telethon is missing. Install it first:  pip install telethon")
        return 1
    HOME.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(HOME, 0o700)
    except OSError:
        pass
    api_file = HOME / "api.json"
    if api_file.exists():
        keys = json.loads(api_file.read_text())
        print(f"Using the API keys saved in {api_file}")
    else:
        print("Open https://my.telegram.org, sign in, choose 'API development tools',")
        print("create an app (any name), then copy the two values here.")
        api_id = input("api_id: ").strip()
        api_hash = getpass.getpass("api_hash (hidden while you type): ").strip()
        if not api_id.isdigit() or len(api_hash) < 20:
            print("These do not look right: api_id is a number, api_hash is a long code.")
            return 1
        keys = {"api_id": int(api_id), "api_hash": api_hash}
        private_write(api_file, keys)

    session = HOME / "account.session"
    client = TelegramClient(str(session), keys["api_id"], keys["api_hash"],
                            device_model="Telegram MCP (AI assistant)")
    # Telethon asks for the phone number, the login code and the two-step password itself.
    await client.start(password=lambda: getpass.getpass("Two-step password (hidden): "))
    me = await client.get_me()
    await client.disconnect()
    try:
        os.chmod(session, 0o600)
    except OSError:
        pass
    print(f"\nLogged in as {me.first_name or ''} (id {me.id}).")

    owner_file = HOME / "owner.json"
    if not owner_file.exists():
        print("\nOptional: your own personal Telegram account, so the assistant can send you")
        print("reminders and files. Type your @username, or press Enter to skip.")
        owner = input("Your @username: ").strip()
        if owner:
            private_write(owner_file, {"owner": owner if owner.startswith("@") else "@" + owner})
    print(f"\nDone. Everything is in {HOME}. Keep the session file private: it is the account.")
    print("To log this computer out later: Telegram > Settings > Devices, end this session.")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
