from __future__ import annotations

import re
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup


SELFDSTUDYS_PDF_RE = re.compile(
    r"""(?P<url>(?:https?:)?//[^\s"'<>\\)]+?/sitepdfs/[^\s"'<>\\)]+|/sitepdfs/[^\s"'<>\\)]+)""",
    re.IGNORECASE,
)


def extract_selfstudys_candidates(html: str, page_url: str) -> list[str]:
    hostname = (urlparse(page_url).hostname or "").lower()
    if hostname != "selfstudys.com" and not hostname.endswith(".selfstudys.com"):
        return []

    candidates: list[str] = []
    soup = BeautifulSoup(html, "lxml")
    for tag in soup.find_all(attrs={"source": True}):
        source = tag.get("source")
        if source and "/sitepdfs/" in source:
            candidates.append(urljoin(page_url, source))

    for match in SELFDSTUDYS_PDF_RE.finditer(html):
        candidates.append(urljoin(page_url, match.group("url")))

    return list(dict.fromkeys(candidates))
