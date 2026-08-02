import os
from pathlib import Path

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent
DOWNLOAD_DIR = BASE_DIR / "downloads"
TEMP_DIR = BASE_DIR / "temp"

load_dotenv(BASE_DIR / ".env")

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()

MAX_DOWNLOAD_BYTES = int(os.getenv("MAX_DOWNLOAD_BYTES", str(50 * 1024 * 1024)))
REQUEST_TIMEOUT_SECONDS = float(os.getenv("REQUEST_TIMEOUT_SECONDS", "30"))
USER_AGENT = os.getenv(
    "USER_AGENT",
    "Mozilla/5.0 (compatible; PDFDownloaderBot/1.0; +https://telegram.org)",
)
PUBLIC_SEARCH_FALLBACK = os.getenv("PUBLIC_SEARCH_FALLBACK", "1").strip().lower() not in {
    "0",
    "false",
    "no",
}
MAX_PUBLIC_SEARCH_RESULTS = int(os.getenv("MAX_PUBLIC_SEARCH_RESULTS", "8"))
