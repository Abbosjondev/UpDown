"""Tashqi saytlarga xavfsiz HTTP so'rov yuborish (monitoring va ommaviy tekshiruv uchun umumiy).

Xavfsizlik:
* host avval DNS orqali aniqlanadi va faqat global IP lar qabul qilinadi (SSRF himoyasi);
* so'rov hostga emas, aynan tekshirilgan IP ga yuboriladi (DNS rebinding himoyasi);
  `Host` sarlavhasi va TLS (SNI + sertifikat tekshiruvi) asl host nomi bilan qoladi;
* redirectlarga ergashilmaydi, javob tanasi o'qilmaydi (katta javoblar xotirani to'ldirmasin).
"""
import ssl
import time
from dataclasses import dataclass
from urllib.parse import urlparse

import httpx
from django.conf import settings

from .validators import resolve_public_ips, split_url

MAX_CONNECT_ATTEMPTS = 3


@dataclass
class Probe:
    status_code: int
    ms: int
    ip: str
    ssl_days: int | None = None


def _transport() -> httpx.BaseTransport | None:
    """Testlarda almashtiriladi (httpx.MockTransport)."""
    return None


def _ssl_days(response: httpx.Response) -> int | None:
    """Ulanishdagi sertifikatning amal qilish muddati (kunlarda); ma'lum bo'lmasa None."""
    try:
        stream = response.extensions.get('network_stream')
        ssl_object = stream.get_extra_info('ssl_object') if stream is not None else None
        cert = ssl_object.getpeercert() if ssl_object is not None else None
        if not cert or 'notAfter' not in cert:
            return None
        return int((ssl.cert_time_to_seconds(cert['notAfter']) - time.time()) // 86400)
    except Exception:
        return None


def _pinned_url(url: str, ip: str, port: int) -> str:
    parsed = urlparse(url)
    netloc = f'[{ip}]:{port}' if ':' in ip else f'{ip}:{port}'
    return parsed._replace(netloc=netloc, fragment='').geturl()


def _host_header(url: str) -> str:
    parsed = urlparse(url)
    host = parsed.hostname or ''
    if ':' in host:
        host = f'[{host}]'
    default = 443 if parsed.scheme == 'https' else 80
    return host if parsed.port in (None, default) else f'{host}:{parsed.port}'


def send_request(
    method: str,
    url: str,
    *,
    headers: dict | None = None,
    json=None,
    timeout: float = 10,
    ips: list[str] | None = None,
) -> Probe:
    """So'rov yuboradi va Probe qaytaradi. Xavfsiz bo'lmagan manzilda UnsafeURLError, tarmoq xatosida httpx xatosi."""
    started = time.perf_counter()
    host, port = split_url(url)
    ips = ips or resolve_public_ips(host, port)

    request_headers = {'User-Agent': settings.CHECKER_USER_AGENT, 'Host': _host_header(url)}
    request_headers.update(headers or {})

    deadline = time.monotonic() + timeout
    last_error: Exception | None = None
    for ip in ips[:MAX_CONNECT_ATTEMPTS]:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        try:
            with httpx.Client(transport=_transport(), timeout=remaining, follow_redirects=False) as client:
                with client.stream(
                    method,
                    _pinned_url(url, ip, port),
                    headers=request_headers,
                    json=json,
                    extensions={'sni_hostname': host},
                ) as response:
                    days = _ssl_days(response) if url.lower().startswith('https') else None
                    return Probe(
                        status_code=response.status_code,
                        ms=int((time.perf_counter() - started) * 1000),
                        ip=ip,
                        ssl_days=days,
                    )
        except httpx.ConnectError as exc:  # keyingi IP ni sinab ko'ramiz
            last_error = exc
    raise last_error or httpx.ConnectTimeout('Ulanish vaqti tugadi')
