"""Foydalanuvchi kiritgan matnni tekshiriladigan manzilga aylantiradi (frontend lib/target.ts bilan bir xil qoidalar)."""
import ipaddress
import re
from dataclasses import dataclass
from urllib.parse import urlsplit, urlunsplit

SCHEME = re.compile(r'^[a-z][a-z0-9+.-]*://', re.I)
DOMAIN = re.compile(r'^(?=.{1,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{1,62}$', re.I)


class InvalidTarget(ValueError):
    pass


class BlockedTarget(ValueError):
    pass


@dataclass
class Target:
    url: str
    host: str
    is_root: bool  # faqat domenning bosh sahifasi ommaviy ro'yxatga tushadi


def parse_target(raw) -> Target:
    if not isinstance(raw, str):
        raise InvalidTarget
    text = raw.strip()
    if not text or len(text) > 2048 or re.search(r'\s', text):
        raise InvalidTarget

    if not SCHEME.match(text):
        head = re.split(r'[/?#]', text, maxsplit=1)[0]
        if ':' in head and ']' not in head and head.count(':') > 1:  # "2606:4700::1111" — IPv6
            text = f'[{head}]{text[len(head):]}'
        text = f'https://{text}'

    try:
        parts = urlsplit(text)
        host = (parts.hostname or '').lower()
        port = parts.port
    except ValueError:
        raise InvalidTarget
    if parts.scheme not in ('http', 'https') or not host:
        raise InvalidTarget

    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        ip = None

    if ip is None:
        if host == 'localhost' or host.endswith(('.localhost', '.local', '.internal')):
            raise BlockedTarget
        if not DOMAIN.match(host):
            raise InvalidTarget
    if ip is not None and not ip.is_global:
        raise BlockedTarget
    # Faqat standart portlar: boshqacha bo'lsa, xizmat port skanerlashga ishlatilishi mumkin.
    if port not in (None, 80 if parts.scheme == 'http' else 443):
        raise BlockedTarget

    netloc = f'[{host}]' if ip is not None and ip.version == 6 else host
    path = parts.path or '/'
    url = urlunsplit((parts.scheme, netloc, path, parts.query, ''))
    return Target(url=url, host=host, is_root=path == '/' and not parts.query)
