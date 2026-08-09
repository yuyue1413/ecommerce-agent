from __future__ import annotations

from ipaddress import ip_address
from urllib.parse import urljoin, urlsplit, urlunsplit

from fastapi import HTTPException, Request

from app.core.config import get_settings


_LOCAL_ONLY_HOSTS = {"localhost", "127.0.0.1", "0.0.0.0", "::1", "10.0.2.2"}


def public_base_url_from_request(request: Request) -> str:
    configured = _clean_base(get_settings().chat_attachment_public_base_url)
    if configured:
        if _is_local_only_url(configured):
            raise HTTPException(
                status_code=503,
                detail={
                    "code": "ATTACHMENT_PUBLIC_URL_INVALID",
                    "message": "CHAT_ATTACHMENT_PUBLIC_BASE_URL must not use localhost, 127.0.0.1, 0.0.0.0, ::1, or 10.0.2.2",
                },
            )
        return configured

    forwarded = _forwarded_base_url(request)
    if forwarded and not _is_local_only_url(forwarded):
        return forwarded

    request_base = _clean_base(str(request.base_url))
    if request_base and not _is_local_only_url(request_base):
        return request_base

    raise HTTPException(
        status_code=503,
        detail={
            "code": "ATTACHMENT_PUBLIC_URL_UNAVAILABLE",
            "message": "Configure CHAT_ATTACHMENT_PUBLIC_BASE_URL to a public or LAN-reachable backend URL before using image attachments",
        },
    )


def attachment_response_base_url_from_request(request: Request) -> str:
    configured = _clean_base(get_settings().chat_attachment_public_base_url)
    if configured and not _is_local_only_url(configured):
        return configured

    forwarded = _forwarded_base_url(request)
    if forwarded and not _is_local_only_url(forwarded):
        return forwarded

    return _clean_base(str(request.base_url))


def normalize_external_image_url(value: str, *, public_base_url: str | None = None) -> str | None:
    url = str(value or "").strip()
    if not url:
        return None
    if url.startswith("data:image/"):
        return url
    base = _clean_base(public_base_url or get_settings().chat_attachment_public_base_url)
    if not url.startswith(("http://", "https://")):
        if not base or _is_local_only_url(base):
            return None
        url = urljoin(base.rstrip("/") + "/", url.lstrip("/"))
    if _is_local_only_url(url):
        if base and not _is_local_only_url(base) and _is_attachment_path(url):
            url = _replace_origin(url, base)
        else:
            return None
    return url


def is_local_only_url(value: str) -> bool:
    return _is_local_only_url(value)


def _forwarded_base_url(request: Request) -> str | None:
    public = request.headers.get("x-public-base-url")
    if public:
        return _clean_base(public)
    host = request.headers.get("x-forwarded-host") or request.headers.get("host")
    if not host:
        return None
    proto = request.headers.get("x-forwarded-proto") or request.url.scheme or "http"
    prefix = request.headers.get("x-forwarded-prefix", "").strip("/")
    base = f"{proto}://{host}"
    if prefix:
        base = f"{base}/{prefix}"
    return _clean_base(base)


def _clean_base(value: str | None) -> str:
    text = str(value or "").strip()
    if not text:
        return ""
    return text.rstrip("/")


def _is_attachment_path(value: str) -> bool:
    return "/api/chat/attachments/" in urlsplit(value).path


def _replace_origin(value: str, base: str) -> str:
    source = urlsplit(value)
    target = urlsplit(base)
    return urlunsplit((target.scheme, target.netloc, source.path, source.query, source.fragment))


def _is_local_only_url(value: str) -> bool:
    parsed = urlsplit(str(value or "").strip())
    host = parsed.hostname
    if not host:
        return False
    host_text = host.strip("[]").lower()
    if host_text in _LOCAL_ONLY_HOSTS or host_text.endswith(".localhost"):
        return True
    try:
        parsed_ip = ip_address(host_text)
    except ValueError:
        return False
    return parsed_ip.is_loopback or parsed_ip.is_unspecified
