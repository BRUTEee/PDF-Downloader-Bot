import logging
import re

from telegram import Update
from telegram.error import TelegramError
from telegram.ext import ContextTypes

from services.downloader import DownloadTooLargeError, InvalidPdfError, download_pdf
from services.finder import PdfNotFoundError, ProtectedPdfError, find_pdf_url, normalize_url


logger = logging.getLogger(__name__)
URL_RE = re.compile(r"https?://[^\s<>]+")


def extract_first_url(text: str) -> str | None:
    match = URL_RE.search(text)
    if not match:
        return None
    return match.group(0).rstrip(".,;)]}")


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    del context
    if not update.message or not update.message.text:
        return

    text = update.message.text.strip()
    extracted_url = extract_first_url(text)
    if not extracted_url:
        await update.message.reply_text("Send me a valid http:// or https:// link.")
        return

    try:
        url = normalize_url(extracted_url)
    except ValueError as exc:
        await update.message.reply_text(str(exc))
        return

    status_message = await update.message.reply_text("Looking for a PDF on that page...")
    try:
        pdf_url = await find_pdf_url(url)
        await status_message.edit_text("PDF found. Downloading it now...")
        pdf_path = await download_pdf(pdf_url, referer=url)

        await status_message.edit_text("Download complete. Sending the PDF...")
        with pdf_path.open("rb") as document:
            await update.message.reply_document(document=document, filename=pdf_path.name)
        try:
            await status_message.delete()
        except TelegramError:
            await status_message.edit_text("PDF sent.")
    except PdfNotFoundError as exc:
        await status_message.edit_text(str(exc))
    except ProtectedPdfError as exc:
        await status_message.edit_text(str(exc))
    except DownloadTooLargeError as exc:
        await status_message.edit_text(str(exc))
    except InvalidPdfError as exc:
        await status_message.edit_text(str(exc))
    except KeyboardInterrupt:
        await status_message.edit_text(
            "The request was interrupted before a PDF could be downloaded. Please try again with a different link."
        )
    except Exception as exc:
        logger.exception("Failed to process URL %s", url, exc_info=exc)
        await status_message.edit_text(
            "Something went wrong while processing that page. Try another link, or send a direct PDF link."
        )
