from __future__ import annotations

from urllib.parse import urlparse


def protected_platform_message(url: str, html: str) -> str | None:
    hostname = (urlparse(url).hostname or "").lower()
    lower_html = html.lower()

    if hostname == "scribd.com" or hostname.endswith(".scribd.com"):
        if "download as pdf" in lower_html or "sign in" in lower_html or "available formats" in lower_html:
            return (
                "This Scribd page appears to be gated by Scribd access controls rather than a public direct PDF link. "
                "The document is not publicly downloadable from an anonymous session, and I could not find a matching public PDF copy from normal web results. "
                "It likely needs Scribd login, subscription, or download permission."
            )

    return None
