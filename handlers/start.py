from telegram import Update
from telegram.ext import ContextTypes


HELP_TEXT = (
    "Send me a page or share link and I will try to return the PDF.\n\n"
    "Supported now:\n"
    "- Direct public PDF links\n"
    "- Pages with exposed PDF links\n"
    "- SelfStudys hidden viewer PDFs\n"
    "- Google Drive public file links\n"
    "- Dropbox public file links\n"
    "- GitHub blob/raw PDF links\n"
    "- Public web-search fallback by page title\n\n"
    "Protected sites such as Scribd may show a document in your browser without exposing a public PDF. "
    "For those, I can only work with an official/public download link or a public copy."
)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    del context
    if update.message:
        await update.message.reply_text(HELP_TEXT)


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await start(update, context)


async def status(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    del context
    if update.message:
        await update.message.reply_text(
            "Bot is running. Extractors loaded: generic HTML, SelfStudys, Google Drive, Dropbox, GitHub, public-search fallback."
        )
