---
name: telegram-mcp
description: Set up Telegram as a tool the assistant can use (send, receive, read channels, download, talk to bots, schedule reminders), through a Telegram user account, a bot, or both. Use when the user wants to connect Telegram to Claude Code, the Claude app or Google Antigravity, or asks how to make Telegram a tool for their AI assistant.
---

# Telegram MCP

You are helping a person make Telegram a tool their assistant can use. Speak their language, simply. Assume
they are not a programmer. This folder holds `setup.py` (does the work and shows ✔ or ✖ for every step),
`account/` (a Telegram user account, the whole API) and `bot/` (a bot, the whole Bot API). A smaller download
may hold only one of the two; then offer only that one. On Windows write `py` instead of `python3`.

## Rule 1. Introduce and ask. Do nothing else first

Your first reply only explains and asks. Before the person chooses, do not run a command, install, copy,
check Python, edit a settings file or link anything. Use your question tool if you have one. Say, in their
language and in your own simple words:

1. What this is: a tool that lets you use Telegram when they ask. It is not an agent that lives in Telegram:
   it does not run by itself and does not reply to people by itself.
2. What will happen if they continue: files go in `~/.telegram-mcp`, they sign in themselves in a terminal,
   then the setup looks for assistants on this computer (Claude Code, the Claude app, Antigravity), asks
   about each one it finds, links only those they accept, and tests the tool. It can all be undone.
3. The choices, what each can do, and an example of each:

| | Account | Bot | Both |
|---|---|---|---|
| What it is | a normal Telegram account, best a second one made for the assistant | a bot they create in a minute | the two together |
| Can | read old messages, channels and groups, join, use other bots, schedule reminders, files to 2 GB | send to them, receive what people send to the bot, files 20 MB down and 50 MB up | all of it |
| Cannot | nothing the account itself cannot | read old messages, write first to strangers, schedule | |
| Good for | "summarize my group", "download this channel", "remind me tomorrow" | "message me when you finish", collecting requests from people | own work, plus an address for others |
| Needs | a phone number and two keys from my.telegram.org | only @BotFather | both |
| If it leaks | the whole account | the bot only | both |

4. Security notice, always, before asking: the account path should use a separate Telegram account on another
   number, not their personal one, added only to the chats it needs. The assistant can read, send and delete
   whatever that account can, and a leaked login file is the whole account. If they still want their personal
   account, say the risk once more in one sentence, and continue only after a clear yes.
5. Ask: account, bot, both, or just more explanation? Recommend the account on a second number for wide use,
   and the bot for a safe start. Wait for the answer.

## Rule 2. Secrets never enter the chat

Never ask for, accept or print the api_hash, phone, code, password, bot token, session file or access key.
They type them only in their own terminal. If they paste one by mistake, tell them to replace it. Never read,
print, copy or upload the files in `~/.telegram-mcp` other than `app/` and `calls.log`.

## The three steps, after they choose

PATH is `account`, `bot` or `both`.

**1. Prepare (you run it).** From this folder: `python3 setup.py install PATH`. If a line says FAILED, explain
it simply and follow its FIX.

**2. Sign in (they run it, in their own terminal).** Prepare them in two lines, then give one command:
`python3 ~/.telegram-mcp/app/setup.py login PATH`
- account: they first open https://my.telegram.org > API development tools and create an app (any name).
- bot: they first open @BotFather, send `/newbot`, and copy the token.
It asks one thing at a time, says ✔ or ✖ after each, and lets them correct a wrong entry. When sign-in
succeeds it finds the assistants on that computer, asks y/n about each, links the accepted ones and tests the
tool. Do not assume they have Antigravity or any other app. Ask only: did it end with the green
"ALL DONE"? If not, ask for the red line and its FIX.

**3. Try (together).** They close the app completely and open it, start a new conversation and write: "Send me
a test message on Telegram". At the first use they allow this tool. You can run
`python3 ~/.telegram-mcp/app/setup.py status` any time: it shows what is done and what is missing.

Offer, do not push: voice notes to text on their computer, with the Whisper large-v3-turbo model (free,
nothing is uploaded, about 1.6 GB once): `~/.telegram-mcp/venv/bin/python -m pip install faster-whisper`
(on Windows `.telegram-mcp\venv\Scripts\python.exe`).

## Last question, after everything works: the internet option

Ask once whether they want the tool to work with this computer off. Say it is optional and most people do not
need it. First mention the two ways that need no hosting: keep the Claude app open on the computer and use it
from the phone, or Claude Code Remote Control. Before anything else, tell them the risks plainly:
- their Telegram login will be used by a program reachable from the internet;
- whoever gets the access key controls the account: reads, sends, deletes;
- the account tool can run programs on that machine, so use a separate server, never a personal computer;
- text in channels can try to trick the assistant;
- use a separate Telegram account, and always HTTPS.
Official guidance: https://modelcontextprotocol.io/specification/2025-06-18/basic/security_best_practices and
https://support.claude.com/en/articles/11175166-get-started-with-custom-connectors-using-remote-mcp

Only if they still want it, they run `setup.py remote account` (or `bot`) on that server, in their own
terminal. It repeats the risks, requires them to type their consent, creates the access key and shows the
next steps. `setup.py serve account` runs it on 127.0.0.1:8765, for a reverse proxy with HTTPS in front.
Never run `remote` or `serve` for them, and never put it online without the key and HTTPS. Link it with:
- Claude Code: `claude mcp add --transport http --scope user telegram-mcp https://DOMAIN/mcp --header "Authorization: Bearer KEY"`
- Antigravity: `"telegram-mcp": {"serverUrl": "https://DOMAIN/mcp", "headers": {"Authorization": "Bearer KEY"}}`
- claude.ai: a custom connector with the URL, and the key as a request header.
They put the key in themselves.

## Staying safe, in one short message at the end

- Lost computer: Telegram > Settings > Devices, end the session. Leaked bot token: @BotFather > /revoke.
- No mass messages or mass joining: Telegram bans for it and watches unofficial clients.
- Ask before posting, deleting or leaving, unless they asked for exactly that.
- Undo the linking: `python3 ~/.telegram-mcp/app/setup.py disconnect`.
