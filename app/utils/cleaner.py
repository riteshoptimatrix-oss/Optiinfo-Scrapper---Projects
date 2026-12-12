"""Data cleaning, URL validation, and deduplication helpers."""

import re
from typing import Optional
from urllib.parse import urljoin, urlparse

_WHITESPACE_RE = re.compile(r"\s+")
_INVALID_HREF_PREFIXES = ("#", "javascript:", "mailto:", "tel:")


def normalize_text(value: Optional[str]) -> Optional[str]:
    """Collapse whitespace, normalize NBSP, preserve Unicode, and return None if empty."""
    if value is None:
        return None
    cleaned = _WHITESPACE_RE.sub(" ", value.replace("\xa0", " ")).strip()
    return cleaned if cleaned else None


def clean_url(raw_url: Optional[str], base_url: str) -> Optional[str]:
    """Resolve relative URLs, validate http/https scheme, and reject internal Optiinfo links."""
    if not raw_url:
        return None

    candidate = raw_url.strip()
    if not candidate:
        return None

    lowered = candidate.lower()
    if lowered.startswith(_INVALID_HREF_PREFIXES):
        return None

    resolved = urljoin(base_url, candidate)
    parsed = urlparse(resolved)

    if parsed.scheme.lower() not in ("http", "https") or not parsed.netloc:
        return None

    # Do not accidentally save an Optiinfo portfolio/upload URL as the external project site
    hostname = parsed.netloc.lower()
    if hostname == "optiinfo.com" or hostname.endswith(".optiinfo.com"):
        return None

    return resolved
