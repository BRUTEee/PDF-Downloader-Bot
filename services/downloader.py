from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import unquote, urlparse

import httpx

from config import DOWNLOAD_DIR, MAX_DOWNLOAD_BYTES, REQUEST_TIMEOUT_SECONDS, USER_AGENT


class DownloadTooLargeError(Exception):
    pass


class InvalidPdfError(Exception):
    pass


def _safe_filename(url: str) -> str:
    parsed = urlparse(url)
    name = unquote(Path(parsed.path).name) or "download.pdf"
    name = re.sub(r"[^A-Za-z0-9._ -]+", "_", name).strip(" ._")
    if not name.lower().endswith(".pdf"):
        name = f"{name or 'download'}.pdf"
    return name


def _unique_path(directory: Path, filename: str) -> Path:
    path = directory / filename
    if not path.exists():
        return path

    stem = path.stem
    suffix = path.suffix
    counter = 2
    while True:
        candidate = directory / f"{stem}_{counter}{suffix}"
        if not candidate.exists():
            return candidate
        counter += 1


async def download_pdf(url: str, referer: str | None = None) -> Path:
    DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
    destination = _unique_path(DOWNLOAD_DIR, _safe_filename(url))
    headers = {"User-Agent": USER_AGENT, "Accept": "application/pdf,*/*"}
    if referer:
        headers["Referer"] = referer
    timeout = httpx.Timeout(REQUEST_TIMEOUT_SECONDS)

    bytes_written = 0
    first_bytes = b""
    async with httpx.AsyncClient(follow_redirects=True, headers=headers, timeout=timeout) as client:
        async with client.stream("GET", url) as response:
            response.raise_for_status()

            content_length = response.headers.get("content-length")
            if content_length and int(content_length) > MAX_DOWNLOAD_BYTES:
                raise DownloadTooLargeError("The PDF is larger than the configured limit.")

            with destination.open("wb") as file:
                async for chunk in response.aiter_bytes(chunk_size=64 * 1024):
                    if not chunk:
                        continue
                    bytes_written += len(chunk)
                    if bytes_written > MAX_DOWNLOAD_BYTES:
                        destination.unlink(missing_ok=True)
                        raise DownloadTooLargeError("The PDF is larger than the configured limit.")
                    if len(first_bytes) < 5:
                        first_bytes += chunk[: 5 - len(first_bytes)]
                    file.write(chunk)

    if bytes_written == 0 or not first_bytes.startswith(b"%PDF-"):
        destination.unlink(missing_ok=True)
        raise InvalidPdfError("The downloaded file does not look like a valid PDF.")

    return destination
