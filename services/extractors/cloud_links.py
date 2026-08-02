from __future__ import annotations

import re
from urllib.parse import parse_qs, urlencode, urlparse, urlunparse


GOOGLE_DRIVE_FILE_RE = re.compile(r"/file/d/([^/]+)")
GITHUB_BLOB_RE = re.compile(r"^/([^/]+)/([^/]+)/blob/([^/]+)/(.+)$")


def direct_link_candidates(url: str) -> list[str]:
    parsed = urlparse(url)
    hostname = (parsed.hostname or "").lower()

    if hostname in {"drive.google.com", "docs.google.com"}:
        return _google_drive_candidates(url)
    if hostname.endswith("dropbox.com"):
        return [_dropbox_direct_url(parsed)]
    if hostname == "github.com":
        candidate = _github_raw_url(parsed)
        return [candidate] if candidate else []
    if hostname == "raw.githubusercontent.com":
        return [url]

    return []


def _google_drive_candidates(url: str) -> list[str]:
    parsed = urlparse(url)
    file_id = None

    match = GOOGLE_DRIVE_FILE_RE.search(parsed.path)
    if match:
        file_id = match.group(1)
    else:
        query = parse_qs(parsed.query)
        file_id = (query.get("id") or [""])[0]

    if not file_id:
        return []

    return [
        f"https://drive.google.com/uc?export=download&id={file_id}",
        f"https://drive.usercontent.google.com/download?id={file_id}&export=download",
    ]


def _dropbox_direct_url(parsed) -> str:
    query = parse_qs(parsed.query)
    query.pop("dl", None)
    query.pop("raw", None)
    query["dl"] = ["1"]
    return urlunparse(parsed._replace(query=urlencode(query, doseq=True)))


def _github_raw_url(parsed) -> str | None:
    match = GITHUB_BLOB_RE.match(parsed.path)
    if not match:
        return None
    owner, repo, branch, file_path = match.groups()
    return f"https://raw.githubusercontent.com/{owner}/{repo}/{branch}/{file_path}"
