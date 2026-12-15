import logging

import httpx
from django.conf import settings
from django.core.cache import cache
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from monitors.net import send_request
from monitors.validators import DnsError, UnsafeURLError, resolve_public_ips, split_url

from . import geo
from .board import get_board, invalidate_board
from .models import PublicCheck
from .target import BlockedTarget, InvalidTarget, parse_target

logger = logging.getLogger(__name__)


class PublicView(APIView):
    """Ommaviy (kirishsiz) endpoint: eskirgan Authorization sarlavhasi 401 bermasligi uchun JWT o'chirilgan."""

    authentication_classes: list = []
    permission_classes = [AllowAny]


class CheckView(PublicView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'public_check'

    def post(self, request):
        data = request.data
        try:
            target = parse_target(data.get('target') if hasattr(data, 'get') else None)
        except InvalidTarget:
            return Response({'error': 'invalid'}, status=400)
        except BlockedTarget:
            return Response({'error': 'blocked'}, status=400)

        # Bitta saytni ko'p marta tekshirib, uni "urib" yuborishning oldini olish.
        key = f'public-check-host:{target.host}'
        cache.add(key, 0, 60)
        if cache.incr(key) > settings.PUBLIC_CHECK_HOST_LIMIT:
            return Response({'error': 'host_limited'}, status=429)

        host, port = split_url(target.url)
        ips: list[str] = []
        try:
            ips = resolve_public_ips(host, port)
        except DnsError:
            pass  # sayt topilmadi: natija "ishlamayapti", IP yo'q
        except UnsafeURLError:
            return Response({'error': 'blocked'}, status=400)

        up, code, ms, ssl_days, ip = False, None, 0, None, ips[0] if ips else None
        if ips:
            try:
                probe = send_request('GET', target.url, timeout=settings.PUBLIC_CHECK_TIMEOUT, ips=ips)
                code, ms, ssl_days, ip = probe.status_code, probe.ms, probe.ssl_days, probe.ip
                up = code < 400
            except UnsafeURLError:
                return Response({'error': 'blocked'}, status=400)
            except httpx.HTTPError as exc:
                ms = int(settings.PUBLIC_CHECK_TIMEOUT * 1000) if isinstance(exc, httpx.TimeoutException) else 0
            except Exception:
                logger.exception('Ommaviy tekshiruv kutilmagan xato berdi (%s)', target.host)

        place = geo.lookup(ip)
        if target.is_root:
            PublicCheck.objects.create(
                host=target.host,
                up=up,
                status_code=code,
                response_time_ms=ms,
                ip=ip,
                country=(place or {}).get('cc', ''),
                city=((place or {}).get('city') or '')[:100],
                org=((place or {}).get('org') or '')[:200],
            )
            invalidate_board()

        return Response({'up': up, 'code': code, 'ms': ms, 'url': target.url, 'sslDays': ssl_days, 'ip': ip, 'geo': place})


class BoardView(PublicView):
    def get(self, request):
        return Response(get_board())
