from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable
from urllib.parse import parse_qs, quote_plus, unquote, urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

from config import MAX_PUBLIC_SEARCH_RESULTS, PUBLIC_SEARCH_FALLBACK, REQUEST_TIMEOUT_SECONDS, USER_AGENT
from services.extractors import HTML_EXTRACTORS, direct_link_candidates, protected_platform_message


PDF_URL_RE = re.compile(
    r"""(?P<url>(?:https?:)?//[^\s"'<>\\]+?\.pdf(?:\?[^\s"'<>\\]*)?|[^\s"'<>\\]+?\.pdf(?:\?[^\s"'<>\\]*)?)""",
    re.IGNORECASE,
)
TITLE_CLEANUP_RE = re.compile(r"\s*(?:\|\s*PDF.*|-\s*Scribd.*)$", re.IGNORECASE)
BLOCKED_ALTERNATIVE_HOST_PARTS = (
    "scribd.com",
    "vdownloaders.com",
    "scribddownloader",
    "docdownloader",
    "downloader",
    "pinterest.",
)


@dataclass(frozen=True)
class PdfCandidate:
    url: str
    source: str
    label: str = ""


class PdfNotFoundError(Exception):
    pass


class ProtectedPdfError(Exception):
    pass


def normalize_url(url: str) -> str:
    parsed = urlparse(url.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("Please send a valid http:// or https:// link.")
    return parsed.geturl()


def _clean_candidate_url(raw_url: str, page_url: str) -> str | None:
    raw_url = unquote(raw_url.strip().strip("\"'()[]{}<>.,;"))
    if not raw_url or raw_url.lower().startswith(("mailto:", "tel:", "javascript:")):
        return None
    if raw_url.startswith("//"):
        raw_url = f"{urlparse(page_url).scheme}:{raw_url}"
    absolute = urljoin(page_url, raw_url)
    parsed = urlparse(absolute)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return None
    return parsed.geturl()


def _candidate_score(candidate: PdfCandidate) -> int:
    url = candidate.url.lower()
    score = 0
    if ".pdf" in urlparse(url).path:
        score += 50
    if "/sitepdfs/" in urlparse(url).path:
        score += 50
    if candidate.source.startswith("extractor:"):
        score += 40
    if candidate.source in {"a[href]", "embed[src]", "iframe[src]", "object[data]"}:
        score += 25
    if any(word in url for word in ("download", "pdf", "document", "file", "attachment")):
        score += 10

    label_text = candidate.label
    if not isinstance(label_text, str):
        label_text = " ".join(str(item) for item in label_text or []) # pyright: ignore[reportGeneralTypeIssues]
    if any(word in label_text.lower() for word in ("download", "pdf", "view", "document")):
        score += 5
    return score


def _unique_candidates(candidates: Iterable[PdfCandidate]) -> list[PdfCandidate]:
    unique: dict[str, PdfCandidate] = {}
    for candidate in candidates:
        unique.setdefault(candidate.url, candidate)
    return sorted(unique.values(), key=_candidate_score, reverse=True)


def _is_pdfish_candidate(url: str) -> bool:
    path = urlparse(url).path.lower()
    return path.endswith(".pdf") or ".pdf" in path or "/sitepdfs/" in path


def extract_pdf_candidates(html: str, page_url: str) -> list[PdfCandidate]:
    soup = BeautifulSoup(html, "lxml")
    candidates: list[PdfCandidate] = []

    tag_attributes = (
        ("a", "href"),
        ("embed", "src"),
        ("iframe", "src"),
        ("object", "data"),
        ("source", "src"),
        ("div", "source"),
        ("link", "href"),
        ("meta", "content"),
    )
    for tag_name, attribute in tag_attributes:
        for tag in soup.find_all(tag_name):
            value = tag.get(attribute)
            if not value:
                continue
            cleaned = _clean_candidate_url(value, page_url) # pyright: ignore[reportArgumentType]
            if cleaned and _is_pdfish_candidate(cleaned):
                label = " ".join(tag.stripped_strings)
                candidates.append(PdfCandidate(cleaned, f"{tag_name}[{attribute}]", label))

    for match in PDF_URL_RE.finditer(html):
        cleaned = _clean_candidate_url(match.group("url"), page_url)
        if cleaned:
            candidates.append(PdfCandidate(cleaned, "html"))

    for extractor in HTML_EXTRACTORS:
        for candidate_url in extractor(html, page_url):
            cleaned = _clean_candidate_url(candidate_url, page_url)
            if cleaned:
                candidates.append(PdfCandidate(cleaned, f"extractor:{extractor.__name__}"))

    return _unique_candidates(candidates)


async def find_pdf_url(page_url: str) -> str:
    page_url = normalize_url(page_url)
    headers = {"User-Agent": USER_AGENT, "Accept": "text/html,application/pdf,*/*"}
    timeout = httpx.Timeout(REQUEST_TIMEOUT_SECONDS)
    async with httpx.AsyncClient(follow_redirects=True, headers=headers, timeout=timeout) as client:
        for candidate_url in direct_link_candidates(page_url):
            if await _looks_like_pdf(client, candidate_url):
                return candidate_url

        response = await client.get(page_url, timeout=httpx.Timeout(8.0))
        response.raise_for_status()

        content_type = response.headers.get("content-type", "").lower()
        final_url = str(response.url)
        if "application/pdf" in content_type or urlparse(final_url).path.lower().endswith(".pdf"):
            return final_url

        candidates = extract_pdf_candidates(response.text, final_url)
        for candidate in candidates:
            if await _looks_like_pdf(client, candidate.url):
                return candidate.url

        protected_message = protected_platform_message(final_url, response.text)
        if protected_message:
            alternative = await _find_public_alternative_pdf(client, final_url, response.text)
            if alternative:
                return alternative
            raise ProtectedPdfError(protected_message)

        alternative = await _find_public_alternative_pdf(client, final_url, response.text)
        if alternative:
            return alternative

    raise PdfNotFoundError("I could not find a downloadable PDF on that page.")


def extract_page_title(html: str) -> str | None:
    soup = BeautifulSoup(html, "lxml")
    candidates = []
    if soup.title and soup.title.string:
        candidates.append(soup.title.string)
    for selector in ("h1", 'meta[property="og:title"]', 'meta[name="twitter:title"]'):
        tag = soup.select_one(selector)
        if not tag:
            continue
        value = tag.get("content") if tag.name == "meta" else tag.get_text(" ", strip=True)
        if value:
            candidates.append(value)

    for title in candidates:
        cleaned = TITLE_CLEANUP_RE.sub("", " ".join(title.split())).strip(" -|")
        if len(cleaned) >= 8:
            return cleaned
    return None


async def _find_public_alternative_pdf(client: httpx.AsyncClient, original_url: str, html: str) -> str | None:
    if not PUBLIC_SEARCH_FALLBACK:
        return None

    title = extract_page_title(html)
    if not title:
        return None

    result_urls = await _search_public_web(client, title)
    for result_url in result_urls:
        if _is_blocked_alternative(result_url, original_url):
            continue

        if await _looks_like_pdf(client, result_url):
            return result_url

        try:
            response = await client.get(result_url)
            if response.status_code >= 400:
                continue
            content_type = response.headers.get("content-type", "").lower()
            final_url = str(response.url)
            if "application/pdf" in content_type or urlparse(final_url).path.lower().endswith(".pdf"):
                return final_url
            if "text/html" not in content_type and "application/xhtml" not in content_type:
                continue
            for candidate in extract_pdf_candidates(response.text, final_url):
                if _is_blocked_alternative(candidate.url, original_url):
                    continue
                if await _looks_like_pdf(client, candidate.url):
                    return candidate.url
        except httpx.HTTPError:
            continue

    return None


async def _search_public_web(client: httpx.AsyncClient, title: str) -> list[str]:
    query = quote_plus(f'"{title}" PDF')
    urls: list[str] = []
    search_urls = (
        f"https://html.duckduckgo.com/html/?q={query}",
        f"https://lite.duckduckgo.com/lite/?q={query}",
    )

    for search_url in search_urls:
        try:
            response = await client.get(search_url)
            response.raise_for_status()
        except httpx.HTTPError:
            continue

        soup = BeautifulSoup(response.text, "lxml")
        for link in soup.select("a.result__a, a.result-link"):
            href = link.get("href")
            if not href:
                continue
            cleaned = _unwrap_search_url(href, search_url) # pyright: ignore[reportArgumentType]
            if cleaned and cleaned not in urls:
                urls.append(cleaned)
            if len(urls) >= MAX_PUBLIC_SEARCH_RESULTS:
                return urls
    return urls


def _unwrap_search_url(href: str, search_url: str) -> str | None:
    absolute = urljoin(search_url, href)
    parsed = urlparse(absolute)
    if parsed.netloc.endswith("duckduckgo.com") and parsed.path.startswith("/l/"):
        target = parse_qs(parsed.query).get("uddg", [""])[0]
        absolute = unquote(target) if target else absolute
        parsed = urlparse(absolute)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return None
    return parsed.geturl()


def _is_blocked_alternative(candidate_url: str, original_url: str) -> bool:
    candidate_host = (urlparse(candidate_url).hostname or "").lower()
    original_host = (urlparse(original_url).hostname or "").lower()
    if candidate_host == original_host:
        return True
    return any(part in candidate_host for part in BLOCKED_ALTERNATIVE_HOST_PARTS)


async def _looks_like_pdf(client: httpx.AsyncClient, url: str) -> bool:
    try:
        response = await client.head(url, timeout=httpx.Timeout(5.0))
        if response.status_code < 400:
            content_type = response.headers.get("content-type", "").lower()
            if "application/pdf" in content_type or urlparse(str(response.url)).path.lower().endswith(".pdf"):
                return True
    except httpx.HTTPError:
        pass

    try:
        async with client.stream("GET", url, headers={"Range": "bytes=0-4"}, timeout=httpx.Timeout(5.0)) as response:
            if response.status_code >= 400:
                return False
            content_type = response.headers.get("content-type", "").lower()
            if "application/pdf" in content_type or urlparse(str(response.url)).path.lower().endswith(".pdf"):
                return True
            first_chunk = b""
            async for chunk in response.aiter_bytes():
                first_chunk += chunk
                if len(first_chunk) >= 5:
                    break
            return first_chunk.startswith(b"%PDF-")
    except httpx.HTTPError:
        return False
