---
name: telegram-mcp
description: Set up Telegram as a tool the assistant can use (send, receive, read channels, download, talk to bots, schedule reminders), through a Telegram user account, a bot, or both. Use when the user wants to connect Telegram to Claude Code, the Claude app or Google Antigravity, or asks how to make Telegram a tool for their AI assistant.
---

# Telegram as a tool

You are helping a person make Telegram a tool their AI assistant can use. Go step by step, one step at a
time, and wait for them after each step that needs their hands. Speak in the person's language, simply,
and explain why each step is there. Assume they are not a programmer.

This folder holds everything:
- `account/server.py` and `account/login.py`: a Telegram **user account** with the whole Telegram API.
- `bot/server.py` and `bot/set_token.py`: a Telegram **bot** with the whole Bot API (standard library only).

A smaller download may hold only one of the two folders; then offer only that path.

Both are local MCP servers: the assistant starts them when a conversation begins and stops them when it
ends. Nothing runs in the background, nothing is hosted, and no third-party service sits in between.

## Never do these

- Never ask the person to paste their api_hash, phone number, login code, two-step password, bot token or
  session file into the chat. They type them only into `login.py` or `set_token.py`, in their own terminal.
- Never print, copy, upload or commit anything in `~/.telegram-mcp`.
- Never post in groups or channels, delete, or change the profile during setup.

## Step 1. Choose the path with them

Explain the difference in plain words, then let them choose:

| | User account | Bot | Both |
|---|---|---|---|
| Reads chat history, channels, groups | yes, everything the account can see | no history; only what reaches it, kept 24 hours | yes |
| Joins channels and groups by itself | yes | no, someone must add it | yes |
| Talks to other bots (download bots...) | yes, like a person | only bots that enabled bot-to-bot mode | yes |
| Scheduled messages (reminders sent by Telegram) | yes | no | yes |
| File size | up to 2 GB (4 GB with Premium) | download 20 MB, upload 50 MB | both |
| Needs | a phone number (best: a separate account for the assistant) | only @BotFather | both |
| Risk if leaked | the whole account | only the bot | both |

Recommend the account path for real work, ideally on a second account made for the assistant, and the
bot path for someone who wants a safe start or only needs to receive files and get messages.

## Step 2. Check Python

Run `python3 --version` (Windows: `py --version`). Python 3.10 or newer is needed. If missing, point them
to https://www.python.org/downloads/ and wait.

## Step 3. Make a private folder and environment

Copy this skill's `account` and `bot` folders to `~/.telegram-mcp/app/` (keep them there; the paths below
assume it). Then create a virtual environment there:

```
python3 -m venv ~/.telegram-mcp/venv
~/.telegram-mcp/venv/bin/pip install telethon            # account path only
~/.telegram-mcp/venv/bin/pip install faster-whisper      # optional: voice notes to text
```
On Windows the environment's Python is `%USERPROFILE%\.telegram-mcp\venv\Scripts\python.exe`.
The bot path needs no packages.

## Step 4. Log in (the person does this, in their own terminal)

Account path:
1. They open https://my.telegram.org, sign in with the account's phone number, choose
   "API development tools", create an app (any name and short name), and keep the page open.
2. They run, in a terminal you open for them or their own:
   `~/.telegram-mcp/venv/bin/python ~/.telegram-mcp/app/account/login.py`
   It asks for api_id, api_hash, the phone number, the code Telegram sends, and the two-step password.
   It can also save their personal @username, so the assistant can send them reminders and files.

Bot path:
1. In Telegram they open @BotFather, send `/newbot`, and choose a name and a username ending in "bot".
2. They run `~/.telegram-mcp/venv/bin/python ~/.telegram-mcp/app/bot/set_token.py` (any Python 3 works),
   paste the token (hidden), then press Start in their new bot so it can message them.

Confirm only that the scripts said "Done" or "Saved"; never ask for the values.

## Step 5. Register the tool in their assistant

Use full paths (replace `~` with their home folder). `PY` is the environment's Python.

Claude Code (all projects):
```
claude mcp add --scope user telegram-mcp -- PY ~/.telegram-mcp/app/account/server.py
claude mcp add --scope user telegram-mcp-bot -- PY ~/.telegram-mcp/app/bot/server.py
```

Claude app on the computer: Claude menu > Settings > Developer > Edit Config, and add under "mcpServers"
(file: macOS `~/Library/Application Support/Claude/claude_desktop_config.json`, Windows
`%APPDATA%\Claude\claude_desktop_config.json`, Linux `~/.config/Claude/claude_desktop_config.json`):
```json
"telegram-mcp":     { "command": "PY", "args": ["/home/NAME/.telegram-mcp/app/account/server.py"] },
"telegram-mcp-bot": { "command": "PY", "args": ["/home/NAME/.telegram-mcp/app/bot/server.py"] }
```
Edit the existing file; keep everything already in it. Then quit the app completely and open it again.
While the app is open on the computer, their chats on the phone can use the tool too.

Google Antigravity (app and CLI): add the same entries under "mcpServers" in `~/.gemini/config/mcp_config.json`.

Register only the path they chose.

## Step 6. Give a general permission once

The first time the assistant uses the tool, the app asks for permission. Tell them to choose the option
that allows this tool's actions from now on, so it is not asked before every step. They can change it later.

## Step 7. Test together

In a new conversation:
- account: "read the last 3 messages in my Saved Messages" and "send me 'test' on Telegram";
- bot: "send me 'test' from my bot", then they send the bot a photo and ask "what did I send the bot?";
- a reminder (account): "remind me on Telegram in 2 minutes".
Show them the result, and where the tool's call log is: `~/.telegram-mcp/calls.log`.

## Step 8. Tell them how to stay safe

- The session file is the whole account. If the computer is lost: Telegram > Settings > Devices, end the
  session. A leaked bot token: @BotFather > /revoke.
- Telegram bans accounts used for spam, flooding or fake views, and watches accounts that use unofficial
  clients. Keep use personal and normal; do not mass-message or mass-join.
- Anything the assistant reads from a channel can try to give it instructions. Keep public actions
  (posting, deleting, leaving) behind the person's explicit request.
- Telegram's API terms forbid using data from Telegram to train AI models. Using it in a conversation is
  not training, but do not build datasets from it.

## Optional and advanced: make the tool reachable from the internet

Offer this only if the person asks to use the tool without their computer running (for example from
Claude chats on the phone with the computer off). Explain the risk first, in plain words, and continue
only after they say yes:

- The login file (or bot token) moves to a server on the internet. Anyone who reaches the tool controls
  the Telegram account. A leak is the whole account, not one chat.
- Claude's own help page warns that remote servers can carry hidden instructions, and asks to connect
  only servers you trust: https://support.claude.com/en/articles/11175166-get-started-with-custom-connectors-using-remote-mcp
- The MCP security guidance requires every request to be authenticated:
  https://modelcontextprotocol.io/specification/2025-06-18/basic/security_best_practices

Before suggesting hosting, mention the two options that need no hosting: keep the Claude desktop app open
on the computer (phone chats can then use the tool), or use Claude Code Remote Control.

If they still want it:
1. Use a separate Telegram account made for the assistant, never their main one.
2. Run the server on a machine they control (a small VPS or a home server), not a shared host.
3. Expose it over Streamable HTTP with a maintained proxy that has inbound authentication, for example
   https://github.com/sparfenyuk/mcp-proxy :
   `mcp-proxy --port 8080 --host 127.0.0.1 --auth-bearer-token "$LONG_RANDOM_TOKEN" -- PY server.py`
   Check the exact flags in its README before running. Generate the token with `python3 -c "import secrets; print(secrets.token_urlsafe(48))"`. Keep the proxy
   on 127.0.0.1 and put HTTPS in front of it (a reverse proxy such as Caddy, or a tunnel). Never expose it
   without the token or without HTTPS.
4. Connect the assistant:
   - Claude Code: `claude mcp add --transport http telegram-mcp https://HOST/mcp --header "Authorization: Bearer TOKEN"`
   - Antigravity: in `~/.gemini/config/mcp_config.json`, `"telegram-mcp": {"serverUrl": "https://HOST/mcp", "headers": {"Authorization": "Bearer TOKEN"}}`
   - claude.ai: Settings > Connectors > Add custom connector, with the URL and the token as a request header.
     claude.ai reaches the server from Anthropic's cloud, so it must be public on HTTPS port 443.
5. Tell them how to shut it off fast: stop the server, end the session in Telegram > Settings > Devices,
   and replace the token.
