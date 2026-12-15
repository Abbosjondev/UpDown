import ipaddress
import socket
from urllib.parse import urlparse


class UnsafeURLError(ValueError):
    """URL tekshirish uchun yaroqsiz yoki xavfli (asosiy sinf)."""


class DnsError(UnsafeURLError):
    """Host nomi DNS orqali topilmadi."""


class PrivateAddressError(UnsafeURLError):
    """Host ichki yoki maxsus (global bo'lmagan) manzilga ishora qiladi."""


# ipaddress.is_global qamrab olmaydigan, lekin ichki tarmoqqa "tarjima" qilinishi mumkin bo'lgan diapazonlar.
_EXTRA_BLOCKED = (
    ipaddress.ip_network('64:ff9b::/96'),  # NAT64
    ipaddress.ip_network('2002::/16'),  # 6to4
)


def _is_public(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    if not ip.is_global or ip.is_multicast:
        return False
    return not any(ip in net for net in _EXTRA_BLOCKED if net.version == ip.version)


def resolve_public_ips(host: str, port: int) -> list[str]:
    """Hostni IP manzillarga aylantiradi va HAMMASI global ekanini tekshiradi.

    Qaytarilgan IP lar bilan to'g'ridan-to'g'ri ulanish kerak (monitors.net): shunda DNS "rebinding"
    (tekshiruvdan keyin DNS javobini ichki manzilga almashtirish) hujumi ishlamaydi. IPv4 birinchi turadi.
    """
    try:
        infos = socket.getaddrinfo(host, port, proto=socket.IPPROTO_TCP)
    except (socket.gaierror, UnicodeError):
        raise DnsError('Host nomi topilmadi (DNS xatosi).')

    ips: list[str] = []
    for info in infos:
        raw = info[4][0]
        try:
            ip = ipaddress.ip_address(raw)
        except ValueError:
            raise PrivateAddressError('Ichki yoki maxsus manzillarni monitoring qilish mumkin emas.')
        if not _is_public(ip):
            raise PrivateAddressError('Ichki yoki maxsus manzillarni monitoring qilish mumkin emas.')
        if raw not in ips:
            ips.append(raw)
    if not ips:
        raise DnsError('Host nomi topilmadi (DNS xatosi).')
    ips.sort(key=lambda value: ':' in value)  # IPv4 birinchi (barqaror saralash)
    return ips


def split_url(url: str) -> tuple[str, int]:
    """URL dan (host, port) ni oladi; yaroqsiz bo'lsa UnsafeURLError."""
    parsed = urlparse(url)
    if parsed.scheme not in ('http', 'https'):
        raise UnsafeURLError('Faqat http va https manzillar qo\'llab-quvvatlanadi.')

    host = parsed.hostname
    if not host:
        raise UnsafeURLError('URL da host nomi yo\'q.')

    try:
        port = parsed.port or (443 if parsed.scheme == 'https' else 80)
    except ValueError:
        raise UnsafeURLError('URL dagi port noto\'g\'ri.')
    return host, port


def assert_safe_url(url: str) -> None:
    host, port = split_url(url)
    resolve_public_ips(host, port)
