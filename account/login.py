#!/usr/bin/env python3
"""Sign the Telegram account in. Run it through setup.py, in your own terminal.

Nothing typed here goes to any AI conversation. It saves in ~/.telegram-mcp,
readable only by you: api.json (your app keys), account.session (the login:
whoever has this file controls the account) and, if you want, owner.json.
"""

import asyncio
import getpass
import json
import os
import sys
from pathlib import Path

HOME = Path(os.environ.get("TELEGRAM_MCP_HOME", Path.home() / ".telegram-mcp"))


def private_write(path, data):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(data, f)


def problem(text):
    print(f"\n  ✖ {text}")
    return 1


def ask_keys():
    print("\n  STEP 1 of 3   Your two app keys")
    print("  Open  https://my.telegram.org  > API development tools > create an app (any name).")
    while True:
        api_id = input("  api_id   (a number): ").strip()
        if api_id.isdigit():
            break
        print("  ✖ api_id has digits only. Copy it again.")
    while True:
        api_hash = getpass.getpass("  api_hash (hidden while you paste): ").strip()
        if len(api_hash) == 32 and api_hash.isalnum():
            break
        print("  ✖ api_hash has exactly 32 letters and digits. Copy it again.")
    print("  ✔ keys look right")
    return {"api_id": int(api_id), "api_hash": api_hash}


async def sign_in(client, errors):
    print("\n  STEP 2 of 3   Phone number")
    print("  ! SECURITY: use a separate account made for the assistant, not your personal one.")
    print("    Whatever this account can see, the assistant can read, send and delete.")
    while True:
        phone = input("  Phone with country code (example +905551234567): ").strip().replace(" ", "")
        try:
            await client.send_code_request(phone)
            break
        except errors.PhoneNumberInvalidError:
            print("  ✖ Telegram does not know this number. Write it with + and the country code.")
    print("  ✔ Telegram sent a code to this account (look inside Telegram first)")
    print("\n  STEP 3 of 3   Code")
    while True:
        try:
            await client.sign_in(phone, input("  Code: ").strip())
            return
        except errors.PhoneCodeInvalidError:
            print("  ✖ Wrong code. Try again.")
        except errors.SessionPasswordNeededError:
            print("  ✔ code accepted. This account also has a two-step password.")
            break
    while True:
        try:
            await client.sign_in(password=getpass.getpass("  Two-step password (hidden): "))
            return
        except errors.PasswordHashInvalidError:
            print("  ✖ Wrong password. Try again.")


RENDER = "--render" in sys.argv     # make a text login for an internet server instead of a file


async def main():
    try:
        from telethon import TelegramClient, errors
        from telethon.sessions import StringSession
    except ImportError:
        return problem("Telethon is missing. Run the setup again.")
    HOME.mkdir(parents=True, exist_ok=True)
    os.chmod(HOME, 0o700)
    os.umask(0o077)
    api_file = HOME / "api.json"
    try:
        keys = json.loads(api_file.read_text())
        keys = {"api_id": int(keys["api_id"]), "api_hash": str(keys["api_hash"])}
        print("  ✔ using the app keys you saved before")
    except (OSError, ValueError, KeyError, TypeError):
        keys = ask_keys()
    if RENDER:
        print("\n  A NEW login for your server. It does not touch any login on this computer.")
    session = StringSession() if RENDER else str(HOME / "account.session")
    client = TelegramClient(session, keys["api_id"], keys["api_hash"],
                            device_model="Telegram MCP (AI assistant)")
    try:
        await client.connect()
        if not await client.is_user_authorized():
            await sign_in(client, errors)
        me = await client.get_me()
        text_login = client.session.save() if RENDER else ""
    except errors.ApiIdInvalidError:
        api_file.unlink(missing_ok=True)
        return problem("Telegram refused the app keys. Copy both again from my.telegram.org and start over.")
    except errors.FloodWaitError as exc:
        return problem(f"Too many tries. Telegram asks you to wait {exc.seconds // 60 + 1} minutes.")
    except errors.PhoneCodeExpiredError:
        return problem("The code expired. Start over to get a new one.")
    except errors.RPCError as exc:
        return problem(f"Telegram answered: {exc}")
    except (OSError, asyncio.TimeoutError):
        return problem("No connection to Telegram. Check your internet (or VPN) and start over.")
    finally:
        await client.disconnect()
    private_write(api_file, keys)
    print(f"  ✔ signed in as {me.first_name or me.id}")
    if RENDER:
        return write_render(keys, text_login, me)
    owner_file = HOME / "owner.json"
    if not owner_file.exists():
        print("\n  Optional: YOUR OWN personal account (the one you use every day, not this one),")
        print("  so the assistant can send you things.")
        owner = input("  Your personal @username (Enter = skip): ").strip()
        if owner and me.username and owner.lstrip("@").lower() == me.username.lower():
            print("  ✖ That is the account you just signed in, not your personal one. Skipped.")
            owner = ""
        if owner:
            private_write(owner_file, {"owner": "@" + owner.lstrip("@")})
            print("  ✔ saved")
    return 0


def write_render(keys, text_login, me):
    import secrets
    print("\n  YOUR OWN personal Telegram account: the one you use every day, NOT the account you just")
    print("  signed in. The assistant sends your reminders and files there. Example: @my_name")
    owner = input("  Your personal @username (Enter = skip): ").strip()
    if owner and me.username and owner.lstrip("@").lower() == me.username.lower():
        print("  ✖ That is the account you just signed in, not your personal one. Skipped; set it later.")
        owner = ""
    values = {"TELEGRAM_MCP_API_ID": str(keys["api_id"]), "TELEGRAM_MCP_API_HASH": keys["api_hash"],
              "TELEGRAM_MCP_SESSION": text_login, "TELEGRAM_MCP_KEY": secrets.token_urlsafe(48),
              "TELEGRAM_MCP_OWNER": ("@" + owner.lstrip("@")) if owner else ""}
    out = HOME / "render-secrets.txt"
    fd = os.open(out, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write("Copy each value into the box with the same name on Render. Keep this file private.\n\n")
        for k, v in values.items():
            f.write(f"{k}\n{v}\n\n")
    print(f"\n  ✔ saved for Render in: {out}")
    print("    It holds your login and access key: never paste it into a chat.")
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.exit(asyncio.run(main()))
    except (KeyboardInterrupt, EOFError):
        sys.exit(problem("stopped before finishing. Nothing is linked."))
