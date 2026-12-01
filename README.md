# تيليجرام أداةً لمساعدك الذكي

هذه الحزمة تجعل تيليجرام أداة يستعملها مساعدك الذكي: كلود كود، وتطبيق كلود على الحاسوب، وأنتي جرافيتي من جوجل. يرسل بها ويستقبل، ويقرأ القنوات، وينزّل الملفات، ويكلّم البوتات، ويجدول التذكيرات.

## أسهل طريقة

١. ضع هذا المجلد كما هو في مجلد المهارات:
   - كلود كود: `~/.claude/skills/telegram-mcp/`
   - أنتي جرافيتي: `~/.gemini/config/skills/telegram-mcp/`
٢. افتح محادثة جديدة وقل: «ساعدني أجعل تيليجرام أداة لك».
٣. يأخذ المساعد بيدك خطوة خطوة. وأي سر (رقمك، أو الرمز، أو كلمة المرور) تكتبه أنت في الطرفية، لا في المحادثة.

## ما في الحزمة

- `SKILL.md`: تعليمات الإعداد للمساعد.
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
