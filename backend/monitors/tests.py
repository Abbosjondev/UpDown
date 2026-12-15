import ipaddress
from datetime import timedelta
from unittest import mock

import httpx
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from monitors import tasks
from monitors.models import Monitor, PingLog
from monitors.scheduling import is_due, parse_schedule
from monitors.validators import UnsafeURLError, assert_safe_url

User = get_user_model()

PUBLIC_IP = [(2, 1, 6, '', ('93.184.216.34', 0))]


def fake_dns(mapping=None):
    mapping = mapping or {}

    def _resolve(host, port, *args, **kwargs):
        try:
            ipaddress.ip_address(host)
            return [(2, 1, 6, '', (host, 0))]
        except ValueError:
            pass
        ip = mapping.get(host)
        if ip is None:
            return PUBLIC_IP
        return [(2, 1, 6, '', (ip, 0))]

    return _resolve


class DnsPatchMixin:

    def setUp(self):
        super().setUp()  # type: ignore
        patcher = mock.patch('monitors.validators.socket.getaddrinfo', side_effect=fake_dns())
        self.dns = patcher.start()
        self.addCleanup(patcher.stop)  # type: ignore


class SchedulingTests(TestCase):
    def test_valid_expressions(self):
        for expr in ('* * * * *', '*/5 * * * *', '0 */2 * * 1-5'):
            parse_schedule(expr)

    def test_invalid_expressions(self):
        for expr in ('', 'abc', '* * * *', '* * * * * *', '61 * * * *', 'x * * * *'):
            with self.assertRaises(ValueError, msg=expr):
                parse_schedule(expr)

    def test_never_checked_is_due(self):
        self.assertTrue(is_due('*/5 * * * *', None))

    def test_every_minute_is_due_after_two_minutes(self):
        self.assertTrue(is_due('* * * * *', timezone.now() - timedelta(minutes=2)))

    def test_five_minute_schedule_not_due_right_after_check(self):
        # Oxirgi tekshiruv "hozir" bo'lsa, 5 daqiqalik jadval hali tayyor emas.
        self.assertFalse(is_due('*/5 * * * *', timezone.now()))

    def _due_at(self, expr, last_checked_utc, now_local):
        import celery.schedules as cs

        with mock.patch.object(cs.crontab, 'now', lambda self: now_local):
            return is_due(expr, last_checked_utc)

    def test_cron_hours_are_evaluated_in_schedule_timezone_not_utc(self):
        # settings.CELERY_TIMEZONE = Asia/Tashkent (UTC+5): "har kuni 09:00" = 04:00 UTC.
        from datetime import datetime, timezone as tz
        from zoneinfo import ZoneInfo

        tk = ZoneInfo('Asia/Tashkent')
        yesterday_9 = datetime(2026, 12, 13, 4, 0, 5, tzinfo=tz.utc)
        today_9 = datetime(2026, 12, 14, 4, 0, 5, tzinfo=tz.utc)
        self.assertFalse(self._due_at('0 9 * * *', yesterday_9, datetime(2026, 12, 14, 8, 59, tzinfo=tk)))
        self.assertTrue(self._due_at('0 9 * * *', yesterday_9, datetime(2026, 12, 14, 9, 0, 30, tzinfo=tk)))
        self.assertFalse(self._due_at('0 9 * * *', today_9, datetime(2026, 12, 14, 10, 0, tzinfo=tk)))

    def test_every_n_hours_schedule(self):
        from datetime import datetime, timezone as tz
        from zoneinfo import ZoneInfo

        tk = ZoneInfo('Asia/Tashkent')
        last = datetime(2026, 12, 14, 3, 0, tzinfo=tz.utc)  # 08:00 Toshkent
        self.assertFalse(self._due_at('0 */2 * * *', last, datetime(2026, 12, 14, 9, 0, tzinfo=tk)))
        self.assertTrue(self._due_at('0 */2 * * *', last, datetime(2026, 12, 14, 10, 0, tzinfo=tk)))

    def test_broken_stored_schedule_falls_back_to_every_minute(self):
        self.assertTrue(is_due('garbage', timezone.now() - timedelta(minutes=2)))


class UrlSafetyTests(TestCase):
    def check(self, url, ip='93.184.216.34'):
        with mock.patch('monitors.validators.socket.getaddrinfo', side_effect=fake_dns({'host.test': ip})):
            assert_safe_url(url)

    def test_public_url_ok(self):
        self.check('https://host.test/health')

    def test_rejects_non_http_schemes(self):
        for url in ('ftp://host.test', 'file:///etc/passwd', 'gopher://host.test'):
            with self.assertRaises(UnsafeURLError, msg=url):
                self.check(url)

    def test_rejects_internal_ips_even_via_dns(self):
        for ip in ('127.0.0.1', '10.0.0.5', '192.168.1.1', '169.254.169.254', '172.16.0.1', '0.0.0.0', '::1'):
            with self.assertRaises(UnsafeURLError, msg=ip):
                self.check('http://host.test/', ip=ip)

    def test_rejects_literal_ip_tricks(self):
        # Avvalgi "localhost" so'zini qidiradigan tekshiruv bularni o'tkazib yuborardi.
        for url in ('http://127.1/', 'http://[::1]/', 'http://2130706433/', 'http://169.254.169.254/latest/'):
            with self.assertRaises(UnsafeURLError, msg=url):
                assert_safe_url(url)


class MonitorApiTests(DnsPatchMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.user = User.objects.create_user('alice', password='x')
        self.other = User.objects.create_user('bob', password='x')
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        # Celery brokeriga ulanmaslik uchun.
        p = mock.patch('monitors.views.check_single_monitor.delay')
        self.delay = p.start()
        self.addCleanup(p.stop)

    payload = {'name': 'Site', 'url': 'https://example.com', 'schedule': '*/5 * * * *'}

    def test_requires_auth(self):
        res = APIClient().get('/api/v1/monitors/')
        self.assertEqual(res.status_code, 401)

    def test_create_sets_owner_and_enqueues_first_check(self):
        res = self.client.post('/api/v1/monitors/', self.payload, format='json')
        self.assertEqual(res.status_code, 201, res.content)
        monitor = Monitor.objects.get()
        self.assertEqual(monitor.owner, self.user)
        self.delay.assert_called_once_with(monitor.id)

    def test_create_survives_broker_outage(self):
        self.delay.side_effect = ConnectionError('broker down')
        res = self.client.post('/api/v1/monitors/', self.payload, format='json')
        self.assertEqual(res.status_code, 201)

    def test_cannot_set_system_fields(self):
        res = self.client.post(
            '/api/v1/monitors/',
            {**self.payload, 'consecutive_failures': 99, 'last_status': 'DOWN'},
            format='json',
        )
        self.assertEqual(res.status_code, 201)
        monitor = Monitor.objects.get()
        self.assertEqual(monitor.consecutive_failures, 0)
        self.assertEqual(monitor.last_status, 'PENDING')

    def test_rejects_internal_url(self):
        # "localhost" haqiqiy DNS da 127.0.0.1 ga aylanadi - soxta DNS ham shunday qilsin.
        self.dns.side_effect = fake_dns({'localhost': '127.0.0.1'})
        for url in ('http://localhost/', 'http://127.0.0.1/', 'http://127.1/', 'http://[::1]/', 'ftp://example.com'):
            res = self.client.post('/api/v1/monitors/', {**self.payload, 'url': url}, format='json')
            self.assertEqual(res.status_code, 400, url)
            self.assertIn('url', res.json())

    def test_rejects_bad_schedule_timeout_headers_body(self):
        bad = [
            {'schedule': 'every day'},
            {'schedule': '* * * *'},
            {'timeout': 0},
            {'timeout': 61},
            {'headers': {'a': 1}},
            {'headers': ['x']},
            {'method': 'GET', 'body': {'a': 1}},
        ]
        for extra in bad:
            res = self.client.post('/api/v1/monitors/', {**self.payload, **extra}, format='json')
            self.assertEqual(res.status_code, 400, extra)

    def test_post_with_body_allowed(self):
        res = self.client.post(
            '/api/v1/monitors/', {**self.payload, 'method': 'POST', 'body': {'ping': True}}, format='json'
        )
        self.assertEqual(res.status_code, 201, res.content)

    @override_settings(MAX_MONITORS_PER_USER=2)
    def test_monitor_limit(self):
        for n in range(2):
            payload = {**self.payload, 'url': f'https://example{n}.com'}
            self.assertEqual(self.client.post('/api/v1/monitors/', payload, format='json').status_code, 201)
        payload = {**self.payload, 'url': 'https://example9.com'}
        self.assertEqual(self.client.post('/api/v1/monitors/', payload, format='json').status_code, 400)

    def test_duplicate_url_is_rejected_per_owner(self):
        self.assertEqual(self.client.post('/api/v1/monitors/', self.payload, format='json').status_code, 201)
        for url in ('https://example.com', 'https://example.com/', 'HTTPS://EXAMPLE.COM'):
            res = self.client.post('/api/v1/monitors/', {**self.payload, 'url': url}, format='json')
            self.assertEqual(res.status_code, 400, url)
            self.assertIn('url', res.json())
        # bir xil manzil, lekin boshqa so'rov turi (metod) bilan - mumkin
        res = self.client.post('/api/v1/monitors/', {**self.payload, 'method': 'HEAD'}, format='json')
        self.assertEqual(res.status_code, 201, res.content)
        # boshqa foydalanuvchi bir xil manzilni qo'sha oladi
        other = APIClient()
        other.force_authenticate(self.other)
        self.assertEqual(other.post('/api/v1/monitors/', self.payload, format='json').status_code, 201)

    def test_editing_a_monitor_keeps_its_own_url_valid(self):
        m = Monitor.objects.create(name='m', url='https://a.com', schedule='* * * * *', owner=self.user)
        res = self.client.patch(f'/api/v1/monitors/{m.id}/', {'url': 'https://a.com', 'name': 'yangi'}, format='json')
        self.assertEqual(res.status_code, 200, res.content)

    def test_changing_url_resets_state_and_rechecks(self):
        m = Monitor.objects.create(
            name='m', url='https://a.com', schedule='* * * * *', owner=self.user,
            last_status='DOWN', consecutive_failures=5,
        )
        res = self.client.patch(f'/api/v1/monitors/{m.id}/', {'url': 'https://b.com'}, format='json')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()['last_status'], 'PENDING')
        m.refresh_from_db()
        self.assertEqual((m.last_status, m.consecutive_failures), ('PENDING', 0))
        self.delay.assert_called_once_with(m.id)

    def test_renaming_does_not_trigger_check_but_resuming_does(self):
        m = Monitor.objects.create(name='m', url='https://a.com', schedule='* * * * *', owner=self.user, is_active=False)
        self.client.patch(f'/api/v1/monitors/{m.id}/', {'name': 'x'}, format='json')
        self.delay.assert_not_called()
        self.client.patch(f'/api/v1/monitors/{m.id}/', {'is_active': True}, format='json')
        self.delay.assert_called_once_with(m.id)

    def test_logs_expose_up_down_status(self):
        m = Monitor.objects.create(name='m', url='https://a.com', schedule='* * * * *', owner=self.user)
        PingLog.objects.create(monitor=m, status_code=301, response_time_ms=10)
        PingLog.objects.create(monitor=m, status_code=500, response_time_ms=10)
        PingLog.objects.create(monitor=m, status_code=None, error_message='timeout')
        results = self.client.get(f'/api/v1/monitors/{m.id}/logs/?page_size=10').json()['results']
        self.assertEqual([r['status'] for r in results], ['DOWN', 'DOWN', 'UP'])  # yangisi birinchi

    def test_overview_returns_monitors_with_recent_logs_and_uptime(self):
        a = Monitor.objects.create(name='a', url='https://a.com', schedule='* * * * *', owner=self.user)
        b = Monitor.objects.create(name='b', url='https://b.com', schedule='* * * * *', owner=self.user)
        Monitor.objects.create(name='x', url='https://x.com', schedule='* * * * *', owner=self.other)
        for code in (200, 200, 200, 500):
            PingLog.objects.create(monitor=a, status_code=code, response_time_ms=100)
        res = self.client.get('/api/v1/monitors/overview/')
        self.assertEqual(res.status_code, 200)
        by_id = {item['id']: item for item in res.json()}
        self.assertEqual(set(by_id), {a.id, b.id})
        self.assertEqual(by_id[a.id]['uptime_24h'], 75.0)
        self.assertEqual(len(by_id[a.id]['logs']), 4)
        self.assertEqual(by_id[a.id]['logs'][0]['status'], 'DOWN')  # eng yangi log birinchi
        self.assertIsNone(by_id[b.id]['uptime_24h'])
        self.assertEqual(by_id[b.id]['logs'], [])

    def test_overview_limits_logs_per_monitor(self):
        m = Monitor.objects.create(name='a', url='https://a.com', schedule='* * * * *', owner=self.user)
        PingLog.objects.bulk_create([PingLog(monitor=m, status_code=200, response_time_ms=1) for _ in range(40)])
        item = self.client.get('/api/v1/monitors/overview/').json()[0]
        self.assertEqual(len(item['logs']), 24)

    def test_overview_requires_auth(self):
        self.assertEqual(APIClient().get('/api/v1/monitors/overview/').status_code, 401)

    def test_user_sees_only_own_monitors(self):
        mine = Monitor.objects.create(name='m', url='https://a.com', schedule='* * * * *', owner=self.user)
        theirs = Monitor.objects.create(name='t', url='https://b.com', schedule='* * * * *', owner=self.other)
        res = self.client.get('/api/v1/monitors/')
        self.assertEqual([m['id'] for m in res.json()], [mine.id])
        self.assertEqual(self.client.get(f'/api/v1/monitors/{theirs.id}/').status_code, 404)
        self.assertEqual(self.client.delete(f'/api/v1/monitors/{theirs.id}/').status_code, 404)
        self.assertEqual(self.client.get(f'/api/v1/monitors/{theirs.id}/logs/').status_code, 404)

    def test_update_and_delete(self):
        m = Monitor.objects.create(name='m', url='https://a.com', schedule='* * * * *', owner=self.user)
        res = self.client.patch(f'/api/v1/monitors/{m.id}/', {'is_active': False}, format='json')
        self.assertEqual(res.status_code, 200)
        m.refresh_from_db()
        self.assertFalse(m.is_active)
        self.assertEqual(self.client.delete(f'/api/v1/monitors/{m.id}/').status_code, 204)

    def test_logs_and_stats(self):
        m = Monitor.objects.create(name='m', url='https://a.com', schedule='* * * * *', owner=self.user)
        PingLog.objects.create(monitor=m, status_code=200, response_time_ms=100)
        PingLog.objects.create(monitor=m, status_code=200, response_time_ms=300)
        PingLog.objects.create(monitor=m, status_code=500, response_time_ms=50, error_message='HTTP Error: 500')
        PingLog.objects.create(monitor=m, status_code=None, error_message='timeout')

        logs = self.client.get(f'/api/v1/monitors/{m.id}/logs/').json()
        self.assertEqual(logs['count'], 4)

        stats = self.client.get(f'/api/v1/monitors/{m.id}/stats/').json()
        self.assertEqual(stats['24h']['checks'], 4)
        self.assertEqual(stats['24h']['uptime_percent'], 50.0)
        self.assertEqual(stats['24h']['avg_response_ms'], 200)

    def test_stats_without_data(self):
        m = Monitor.objects.create(name='m', url='https://a.com', schedule='* * * * *', owner=self.user)
        stats = self.client.get(f'/api/v1/monitors/{m.id}/stats/').json()
        self.assertIsNone(stats['24h']['uptime_percent'])

    def test_check_now(self):
        m = Monitor.objects.create(name='m', url='https://a.com', schedule='* * * * *', owner=self.user)
        res = self.client.post(f'/api/v1/monitors/{m.id}/check-now/')
        self.assertEqual(res.status_code, 202)
        self.delay.assert_called_with(m.id)

    def test_check_now_when_broker_down(self):
        m = Monitor.objects.create(name='m', url='https://a.com', schedule='* * * * *', owner=self.user)
        self.delay.side_effect = ConnectionError
        self.assertEqual(self.client.post(f'/api/v1/monitors/{m.id}/check-now/').status_code, 503)


@override_settings(MONITOR_FAILURE_THRESHOLD=3, BOT_TOKEN='123:ABC')
class CheckTaskTests(DnsPatchMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.user = User.objects.create_user('alice', password='x', telegram_id=111, is_bot_active=True)
        self.monitor = Monitor.objects.create(
            name='Site <b>', url='https://example.com', schedule='* * * * *', owner=self.user
        )
        p = mock.patch('monitors.tasks.send_telegram_message.delay')
        self.notify = p.start()
        self.addCleanup(p.stop)

    def run_check(self, status=200, exc=None):
        """Haqiqiy tarmoqsiz: httpx.MockTransport. Qaytadi: transportga kelgan so'rovlar ro'yxati."""
        requests: list[httpx.Request] = []

        def handler(request: httpx.Request) -> httpx.Response:
            requests.append(request)
            if exc:
                raise exc
            return httpx.Response(status)

        with mock.patch('monitors.net._transport', return_value=httpx.MockTransport(handler)):
            tasks.check_single_monitor(self.monitor.id)
        self.monitor.refresh_from_db()
        return requests

    def test_success_marks_up_and_logs(self):
        self.run_check(200)
        self.assertEqual(self.monitor.last_status, 'UP')
        self.assertEqual(self.monitor.consecutive_failures, 0)
        log = PingLog.objects.get()
        self.assertEqual(log.status_code, 200)
        self.assertIsNotNone(log.response_time_ms)
        self.notify.assert_not_called()

    def test_redirect_counts_as_up_and_is_not_followed(self):
        requests = self.run_check(301)
        self.assertEqual(self.monitor.last_status, 'UP')
        self.assertEqual(len(requests), 1)  # Location ga ergashilmadi

    def test_check_updates_last_checked_at(self):
        self.assertIsNone(self.monitor.last_checked_at)
        self.run_check(200)
        self.assertIsNotNone(self.monitor.last_checked_at)

    def test_request_is_pinned_to_validated_ip_with_original_host(self):
        (request,) = self.run_check(200)
        # DNS soxtalashtirilgan: example.com -> 93.184.216.34. So'rov aynan shu IP ga, Host va SNI esa asl nom bilan ketadi.
        self.assertEqual(request.url.host, '93.184.216.34')
        self.assertEqual(request.headers['host'], 'example.com')
        self.assertEqual(request.extensions['sni_hostname'], 'example.com')
        self.assertIn('UpDownBot', request.headers['user-agent'])

    def test_down_only_after_threshold_and_single_notification(self):
        for expected_status, expected_calls in (('PENDING', 0), ('PENDING', 0), ('DOWN', 1), ('DOWN', 1), ('DOWN', 1)):
            self.run_check(500)
            self.assertEqual(self.monitor.last_status, expected_status)
            self.assertEqual(self.notify.call_count, expected_calls)
        self.assertEqual(self.monitor.consecutive_failures, 5)
        user_id, text = self.notify.call_args.args
        self.assertEqual(user_id, self.user.id)
        self.assertIn('🔴', text)
        self.assertIn('Site &lt;b&gt;', text)
        self.assertNotIn('Site <b>', text)

    def test_recovery_notification(self):
        for _ in range(3):
            self.run_check(500)
        self.notify.reset_mock()
        self.run_check(200)
        self.assertEqual(self.monitor.last_status, 'UP')
        self.assertEqual(self.monitor.consecutive_failures, 0)
        self.notify.assert_called_once()
        self.assertIn('🟢', self.notify.call_args.args[1])

    def test_blip_does_not_trigger_down(self):
        self.run_check(200)
        self.run_check(500)
        self.run_check(200)
        self.assertEqual(self.monitor.last_status, 'UP')
        self.notify.assert_not_called()

    def test_network_error_is_logged_not_raised(self):
        self.run_check(exc=httpx.ConnectTimeout('timed out'))
        log = PingLog.objects.get()
        self.assertIsNone(log.status_code)
        self.assertIn('ConnectTimeout', log.error_message)
        self.assertEqual(self.monitor.consecutive_failures, 1)

    def test_unexpected_exception_is_handled(self):
        self.run_check(exc=httpx.InvalidURL('bad'))
        self.assertEqual(self.monitor.consecutive_failures, 1)

    def test_ssrf_blocked_at_check_time(self):
        with mock.patch('monitors.validators.socket.getaddrinfo', side_effect=fake_dns({'example.com': '10.0.0.1'})):
            requests = self.run_check(200)
        self.assertEqual(requests, [])
        self.assertIn('Unsafe URL', PingLog.objects.get().error_message)

    def test_dns_failure_is_logged_as_dns_error(self):
        import socket

        with mock.patch('monitors.validators.socket.getaddrinfo', side_effect=socket.gaierror):
            requests = self.run_check(200)
        self.assertEqual(requests, [])
        self.assertIn('DNS Error', PingLog.objects.get().error_message)

    def test_dns_is_resolved_once_so_rebinding_cannot_swap_the_address(self):
        self.run_check(200)
        # Tekshiruv ham, ulanish ham bitta DNS javobiga tayanadi (ikkinchi so'rov yo'q).
        self.assertEqual(self.dns.call_count, 1)

    def test_get_does_not_send_body(self):
        Monitor.objects.filter(pk=self.monitor.pk).update(body={'a': 1})
        (request,) = self.run_check(200)
        self.assertEqual(request.content, b'')

    def test_post_sends_body(self):
        import json

        Monitor.objects.filter(pk=self.monitor.pk).update(method='POST', body={'a': 1})
        (request,) = self.run_check(200)
        self.assertEqual(json.loads(request.content), {'a': 1})

    def test_missing_or_inactive_monitor_is_ignored(self):
        tasks.check_single_monitor(999999)
        Monitor.objects.filter(pk=self.monitor.pk).update(is_active=False)
        tasks.check_single_monitor(self.monitor.id)
        self.assertEqual(PingLog.objects.count(), 0)

    def test_broker_failure_while_notifying_does_not_break_check(self):
        self.notify.side_effect = ConnectionError('broker down')
        for _ in range(3):
            self.run_check(500)
        self.assertEqual(self.monitor.last_status, 'DOWN')


@override_settings(BOT_TOKEN='123:ABC')
class SendTelegramMessageTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('alice', password='x', telegram_id=111, is_bot_active=True)

    def test_sends_message(self):
        with mock.patch('monitors.tasks.httpx.post', return_value=httpx.Response(200)) as post:
            tasks.send_telegram_message(self.user.id, 'hi')
        self.assertEqual(post.call_args.kwargs['json']['chat_id'], 111)
        self.assertIn('/bot123:ABC/sendMessage', post.call_args.args[0])

    def test_skips_inactive_bot_user(self):
        User.objects.filter(pk=self.user.pk).update(is_bot_active=False)
        with mock.patch('monitors.tasks.httpx.post') as post:
            tasks.send_telegram_message(self.user.id, 'hi')
        post.assert_not_called()

    def test_blocked_bot_deactivates_user(self):
        with mock.patch('monitors.tasks.httpx.post', return_value=httpx.Response(403)):
            tasks.send_telegram_message(self.user.id, 'hi')
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_bot_active)


class DispatchTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('alice', password='x')
        p = mock.patch('monitors.tasks.check_single_monitor.delay')
        self.delay = p.start()
        self.addCleanup(p.stop)

    def make(self, **kw):
        return Monitor.objects.create(
            name='m', url='https://a.com', schedule=kw.pop('schedule', '* * * * *'), owner=self.user, **kw
        )

    def test_new_monitor_is_dispatched_and_marked(self):
        m = self.make()
        self.assertEqual(tasks.check_all_monitors(), 1)
        self.delay.assert_called_once_with(m.id)
        m.refresh_from_db()
        self.assertIsNotNone(m.last_checked_at)

    def test_inactive_monitor_skipped(self):
        self.make(is_active=False)
        self.assertEqual(tasks.check_all_monitors(), 0)

    def test_respects_per_monitor_schedule(self):
        due = self.make(schedule='*/5 * * * *', last_checked_at=timezone.now() - timedelta(minutes=10))
        self.make(schedule='*/5 * * * *', last_checked_at=timezone.now())  # hozirgina tekshirilgan
        self.assertEqual(tasks.check_all_monitors(), 1)
        self.delay.assert_called_once_with(due.id)

    def test_not_dispatched_twice_in_a_row(self):
        self.make()
        tasks.check_all_monitors()
        self.delay.reset_mock()
        self.assertEqual(tasks.check_all_monitors(), 0)
        self.delay.assert_not_called()

    def test_cleanup_old_logs(self):
        m = self.make()
        old = PingLog.objects.create(monitor=m, status_code=200)
        PingLog.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=60))
        PingLog.objects.create(monitor=m, status_code=200)
        self.assertEqual(tasks.cleanup_old_ping_logs(), 1)
        self.assertEqual(PingLog.objects.count(), 1)

    def test_cleanup_old_public_checks(self):
        from checker.models import PublicCheck

        old = PublicCheck.objects.create(host='a.com', up=True)
        PublicCheck.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=30))
        PublicCheck.objects.create(host='b.com', up=True)
        self.assertEqual(tasks.cleanup_old_public_checks(), 1)
        self.assertEqual(PublicCheck.objects.count(), 1)
