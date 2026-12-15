import html
import logging
import time
from datetime import timedelta

import httpx
from celery import shared_task
from django.conf import settings
from django.contrib.auth import get_user_model
from django.utils import timezone

from .models import Monitor, PingLog
from .net import send_request
from .scheduling import is_due
from .validators import DnsError, UnsafeURLError

logger = logging.getLogger(__name__)

MAX_FAILURE_COUNTER = 1000


@shared_task(
    autoretry_for=(httpx.TransportError,),
    retry_backoff=True,
    max_retries=3,
)
def send_telegram_message(user_id: int, text: str) -> None:
    User = get_user_model()
    user = User.objects.filter(id=user_id).first()
    if not user or not user.telegram_id or not user.is_bot_active or not settings.BOT_TOKEN:
        return

    response = httpx.post(
        f'{settings.TELEGRAM_API_URL}/bot{settings.BOT_TOKEN}/sendMessage',
        json={'chat_id': user.telegram_id, 'text': text, 'parse_mode': 'HTML'},
        timeout=10,
    )
    if response.status_code == 403:
        User.objects.filter(id=user_id).update(is_bot_active=False)
    elif response.status_code >= 400:
        logger.warning('Telegram sendMessage xatosi %s: %s', response.status_code, response.text[:200])


def notify_owner(monitor: Monitor, text: str) -> None:
    try:
        send_telegram_message.delay(monitor.owner_id, text)
    except Exception:
        logger.exception('Telegram xabarini navbatga qo\'yib bo\'lmadi (monitor=%s)', monitor.pk)


def perform_request(monitor: Monitor) -> dict:
    result = {'status_code': None, 'response_time_ms': None, 'error_message': None, 'ok': False}
    start = time.perf_counter()
    try:
        probe = send_request(
            monitor.method,
            monitor.url,
            headers=monitor.headers or None,
            json=monitor.body if monitor.body and monitor.method not in ('GET', 'HEAD') else None,
            timeout=monitor.timeout,
        )
        result['status_code'] = probe.status_code
        if probe.status_code < 400:
            result['ok'] = True
        else:
            result['error_message'] = f'HTTP Error: {probe.status_code}'
    except DnsError as exc:
        result['error_message'] = f'DNS Error: {exc}'
    except UnsafeURLError as exc:
        result['error_message'] = f'Unsafe URL: {exc}'
    except Exception as exc:
        result['error_message'] = f'{type(exc).__name__}: {exc}'[:1000]
    result['response_time_ms'] = int((time.perf_counter() - start) * 1000)
    return result


@shared_task
def check_single_monitor(monitor_id: int) -> None:
    monitor = Monitor.objects.select_related('owner').filter(id=monitor_id).first()
    if monitor is None or not monitor.is_active:
        return

    result = perform_request(monitor)
    PingLog.objects.create(
        monitor=monitor,
        status_code=result['status_code'],
        response_time_ms=result['response_time_ms'],
        error_message=result['error_message'],
    )

    previous_status = monitor.last_status
    threshold = settings.MONITOR_FAILURE_THRESHOLD

    if result['ok']:
        failures = 0
        new_status = Monitor.MonitorStatus.UP
    else:
        failures = min(monitor.consecutive_failures + 1, MAX_FAILURE_COUNTER)
        new_status = Monitor.MonitorStatus.DOWN if failures >= threshold else previous_status

    monitor.consecutive_failures = failures
    monitor.last_status = new_status
    monitor.last_checked_at = timezone.now()
    monitor.save(update_fields=['consecutive_failures', 'last_status', 'last_checked_at'])

    name = html.escape(monitor.name)
    url = html.escape(monitor.url)
    if new_status == Monitor.MonitorStatus.DOWN and previous_status != Monitor.MonitorStatus.DOWN:
        reason = html.escape(result['error_message'] or 'noma\'lum xato')
        notify_owner(monitor, f'🔴 <b>{name}</b> ishlamayapti!\n{url}\nSabab: {reason}')
    elif new_status == Monitor.MonitorStatus.UP and previous_status == Monitor.MonitorStatus.DOWN:
        notify_owner(monitor, f'🟢 <b>{name}</b> qayta ishlayapti.\n{url}')


@shared_task
def check_all_monitors() -> int:
    now = timezone.now()
    dispatched = 0
    candidates = Monitor.objects.filter(is_active=True).values('id', 'schedule', 'last_checked_at')
    for item in candidates:
        if not is_due(item['schedule'], item['last_checked_at']):
            continue
        claimed = Monitor.objects.filter(
            id=item['id'], last_checked_at=item['last_checked_at']
        ).update(last_checked_at=now)
        if claimed:
            check_single_monitor.delay(item['id'])
            dispatched += 1
    return dispatched


@shared_task
def cleanup_old_ping_logs() -> int:
    cutoff = timezone.now() - timedelta(days=settings.PINGLOG_RETENTION_DAYS)
    deleted, _ = PingLog.objects.filter(created_at__lt=cutoff).delete()
    return deleted


@shared_task
def cleanup_old_public_checks() -> int:
    from checker.models import PublicCheck

    cutoff = timezone.now() - timedelta(days=settings.PUBLICCHECK_RETENTION_DAYS)
    deleted, _ = PublicCheck.objects.filter(created_at__lt=cutoff).delete()
    return deleted
