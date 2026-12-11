"""A provider's URL as a page may show it or the catalog may store it."""

from urllib.parse import urlsplit, urlunsplit


def public_url(url: str) -> str | None:
    """`url` as the console may show it: scheme, host, port and path only. Credentials (`user:pass@`), a query
    (`?key=`) and a fragment are dropped, since any of them may carry a secret. None when unset."""
    if not url:
        return None
    if "<" in url:  # a `.env.example` placeholder: nothing to hide, and not a URL to parse
        return url
    parts = urlsplit(url)
    if not parts.scheme or not parts.hostname:
        return "(not a URL)"
    host = f"[{parts.hostname}]" if ":" in parts.hostname else parts.hostname
    netloc = host if parts.port is None else f"{host}:{parts.port}"
    return urlunsplit((parts.scheme, netloc, parts.path, "", ""))


def base_url_refusal(url: str) -> str | None:
    """Why `url` cannot be a console provider's base URL, or None: http(s), a host, no credentials, query or
    fragment (a secret goes in the key, never in the URL)."""
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        return "the base URL must be http(s)://host[:port]/path"
    if parts.username or parts.password or parts.query or parts.fragment:
        return "the base URL may not hold credentials, a query or a fragment: the key goes in its own field"
    return None
