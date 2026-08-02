# PDF Downloader Bot

A Telegram bot that accepts a page/share link, finds a public PDF, downloads it, and sends it back.

## Supported

- Direct public PDF links
- Pages with exposed PDF links
- SelfStudys hidden `/sitepdfs/...` viewer PDFs
- Google Drive public file links
- Dropbox public file links
- GitHub `blob` or raw PDF links
- Public web-search fallback by page title

Protected platforms, such as Scribd, can show a document in a browser without exposing a public PDF URL. The bot does not bypass login, subscription, or permission controls.

## Setup

1. Copy `.env.example` to `.env`.
2. Put your BotFather token in `BOT_TOKEN`.
3. Install dependencies if needed:

```powershell
.\venv\Scripts\pip.exe install -r requirements.txt
```

4. Run:

```powershell
.\venv\Scripts\python.exe bot.py
```

## Commands

- `/start` - Show help
- `/help` - Show help
- `/status` - Confirm the bot is running and list loaded extractors
# PDF-Downloader-Bot
