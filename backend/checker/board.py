"""Landingdagi "Ko'p va yaqinda tekshirilganlar" ro'yxati va statistika (oxirgi 24 soat)."""
from datetime import timedelta

from django.core.cache import cache
from django.db.models import Avg, Count, Q
from django.utils import timezone

from .models import PublicCheck

CACHE_KEY = 'public-board:v1'
CACHE_SECONDS = 20
WINDOW = timedelta(hours=24)
TOP = 10
HISTORY = 12
MAX_ROWS = 20000  # juda katta yuklamada ham javob vaqti cheklangan bo'lsin


def _ms(dt) -> int:
    return int(dt.timestamp() * 1000)


def build_board() -> dict:
    since = timezone.now() - WINDOW
    window = PublicCheck.objects.filter(created_at__gte=since)

    totals = window.aggregate(
        checks=Count('id'),
        ok=Count('id', filter=Q(up=True)),
        sites=Count('host', distinct=True),
        avg_ms=Avg('response_time_ms', filter=Q(up=True)),
    )

    rows = window.order_by('host', '-created_at').values(
        'host', 'up', 'status_code', 'response_time_ms', 'ip', 'country', 'city', 'org', 'created_at'
    )[:MAX_ROWS]

    by_host: dict[str, list[dict]] = {}
    for row in rows:
        by_host.setdefault(row['host'], []).append(row)  # har bir ro'yxat: yangisi birinchi

    sites = []
    for host, checks in by_host.items():
        down_since = None
        if not checks[0]['up']:
            for check in checks:
                if check['up']:
                    break
                down_since = check['created_at']
        server_row = next((c for c in checks if c['ip']), None)
        sites.append({
            'host': host,
            'downSince': _ms(down_since) if down_since else None,
            'server': {
                'ip': server_row['ip'],
                'cc': server_row['country'] or None,
                'city': server_row['city'] or None,
                'org': server_row['org'] or None,
            } if server_row else None,
            'count': len(checks),
            'history': [
                {'at': _ms(c['created_at']), 'up': c['up'], 'code': c['status_code'], 'ms': c['response_time_ms']}
                for c in checks[:HISTORY]
            ],
            '_last': checks[0]['created_at'],
        })

    sites.sort(key=lambda s: (s['downSince'] is None, -s['count'], -s['_last'].timestamp()))
    down_now = sum(1 for s in sites if s['downSince'] is not None)
    for site in sites:
        del site['_last']

    checks_total = totals['checks'] or 0
    return {
        'list': sites[:TOP],
        'stats': {
            'checks': checks_total,
            'sites': totals['sites'] or 0,
            'uptime': round(totals['ok'] * 100 / checks_total) if checks_total else None,
            'ms': round(totals['avg_ms']) if totals['avg_ms'] is not None else None,
            'down': down_now,
        },
    }


def get_board() -> dict:
    board = cache.get(CACHE_KEY)
    if board is None:
        board = build_board()
        cache.set(CACHE_KEY, board, CACHE_SECONDS)
    return board


def invalidate_board() -> None:
    cache.delete(CACHE_KEY)
