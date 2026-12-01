# تيليجرام أداةً لمساعدك الذكي

هذه الحزمة تجعل تيليجرام أداة يستعملها مساعدك الذكي: كلود كود، وتطبيق كلود على الحاسوب، وأنتي جرافيتي من جوجل. يرسل بها ويستقبل، ويقرأ القنوات، وينزّل الملفات، ويكلّم البوتات، ويجدول التذكيرات.

> **تنبيه أمني:** الأصل أن تستعمل حسابًا مستقلًا برقم آخر، لا حسابك الشخصي. فالمساعد يقرأ ويرسل ويحذف في كل ما يصل إليه الحساب، ومن حصل على ملف الدخول ملك الحساب كله.

## أسهل طريقة

١. ضع هذا المجلد في مجلد المهارات: `~/.claude/skills/` لكلود كود، أو `~/.gemini/config/skills/` لأنتي جرافيتي.
٢. افتح محادثة جديدة وقل: «ساعدني أجعل تيليجرام أداة لك». يشرح المساعد الطرق ويسألك قبل أي تثبيت.
٣. سجّل الدخول بأمر واحد في نافذة الأوامر. بعده يسألك عن كل مساعد وجده، ويربطه، ويختبر الأداة.

بلا مساعد: `python3 setup.py` داخل هذا المجلد. وفي ويندوز `py setup.py`.

## ما في الحزمة

- `SKILL.md`: تعليمات الإعداد للمساعد.
- `setup.py`: التثبيت والربط والاختبار، وعلامة ✔ أو ✖ لكل خطوة.
- `account/`: أداة الحساب الخاص (كل واجهة تيليجرام). تحتاج مكتبة Telethon.
- `bot/`: أداة البوت (كل واجهة البوتات). لا تحتاج أي مكتبة.

## الأمان باختصار

- ملفات الدخول تُحفظ في `~/.telegram-mcp` ولا يقرؤها غيرك. ملف الجلسة يساوي الحساب كله: لا تشاركه أبدًا.
- لإلغاء دخول هذا الحاسوب: تيليجرام > الإعدادات > الأجهزة. ولرمز بوت تسرّب: ‎@BotFather ثم ‎/revoke.
- استعمل حسابًا مستقلًا للمساعد إن استطعت، ولا ترسل رسائل جماعية ولا تنضم إلى قنوات بالجملة: تيليجرام يحظر ذلك.

## English

**Telegram MCP** makes Telegram a tool for AI assistants (Claude Code, the Claude desktop app, Google Antigravity): read chats and channels, download files, transcribe voice notes locally with Whisper large-v3-turbo, use other bots, send messages and schedule reminders. Two parallel paths: a Telegram user account (the whole Telegram API through Telethon) or a bot (the whole Bot API, standard library only). It is a tool the assistant calls when you ask, not an agent that runs on its own or replies to people.

Put this folder in your skills folder (`~/.claude/skills/telegram-mcp/` or `~/.gemini/config/skills/telegram-mcp/`) and ask your assistant: "help me make Telegram a tool for you". `SKILL.md` walks it through setup step by step. Secrets are typed only into `account/login.py` or `bot/set_token.py`, never into the chat.

License: MIT.

## الموقع والتنزيل

https://ghamine23.github.io/telegram-mcp/
