import socket
from datetime import timedelta
from unittest import mock

import httpx
from django.core.cache import cache
from django.test import SimpleTestCase, TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from monitors.net import Probe

from .models import PublicCheck
from .target import BlockedTarget, InvalidTarget, parse_target

CHECK = '/api/v1/public/check/'
BOARD = '/api/v1/public/board/'
PUBLIC_IP = [(2, 1, 6, '', ('93.184.216.34', 0))]


class ParseTargetTests(SimpleTestCase):
    def test_accepted_forms(self):
        cases = {
            'example.com': ('https://example.com/', 'example.com', True),
            'EXAMPLE.com': ('https://example.com/', 'example.com', True),
            'example.com/check/ping': ('https://example.com/check/ping', 'example.com', False),
            'https://example.com/a?b=1': ('https://example.com/a?b=1', 'example.com', False),
            'http://example.com': ('http://example.com/', 'example.com', True),
            'https://user:pass@example.com/#frag': ('https://example.com/', 'example.com', True),
            '8.8.8.8': ('https://8.8.8.8/', '8.8.8.8', True),
            '2606:4700::1111': ('https://[2606:4700::1111]/', '2606:4700::1111', True),
            'https://example.com:443/': ('https://example.com/', 'example.com', True),
        }
        for raw, (url, host, root) in cases.items():
            t = parse_target(raw)
            self.assertEqual((t.url, t.host, t.is_root), (url, host, root), raw)

    def test_invalid(self):
        for raw in (None, 123, '', '   ', 'no spaces allowed.com', 'localhostt', 'a', 'ftp://example.com', 'x' * 3000,
                    'http://2130706433/', 'exa_mple.com'):
            with self.assertRaises(InvalidTarget, msg=repr(raw)):
                parse_target(raw)

    def test_blocked(self):
        for raw in ('localhost', 'http://localhost/', 'router.local', 'db.internal', '127.0.0.1', '10.1.2.3',
                    '192.168.0.1', '169.254.169.254', '::1', 'example.com:8080', 'http://example.com:443',
                    'https://example.com:80/'):
            with self.assertRaises(BlockedTarget, msg=raw):
                parse_target(raw)


@override_settings(PUBLIC_CHECK_HOST_LIMIT=100)
class CheckApiTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        p = mock.patch('monitors.validators.socket.getaddrinfo', return_value=PUBLIC_IP)
        self.dns = p.start()
        self.addCleanup(p.stop)

    def check(self, target='example.com', probe=None, exc=None):
        patcher = mock.patch(
            'checker.views.send_request',
            side_effect=exc,
            return_value=probe or Probe(status_code=200, ms=120, ip='93.184.216.34', ssl_days=62),
        )
        with patcher as send:
            res = self.client.post(CHECK, {'target': target}, format='json')
        return res, send

    def test_up_result_shape_matches_frontend(self):
        res, send = self.check()
        self.assertEqual(res.status_code, 200, res.content)
        self.assertEqual(res.json(), {
            'up': True, 'code': 200, 'ms': 120, 'url': 'https://example.com/',
            'sslDays': 62, 'ip': '93.184.216.34', 'geo': None,
        })
        self.assertEqual(send.call_args.args, ('GET', 'https://example.com/'))
        self.assertEqual(send.call_args.kwargs['ips'], ['93.184.216.34'])

    def test_http_error_is_down_with_code(self):
        res, _ = self.check(probe=Probe(status_code=503, ms=80, ip='93.184.216.34'))
        data = res.json()
        self.assertFalse(data['up'])
        self.assertEqual(data['code'], 503)

    def test_redirect_counts_as_up(self):
        res, _ = self.check(probe=Probe(status_code=301, ms=50, ip='93.184.216.34'))
        self.assertTrue(res.json()['up'])

    def test_network_error_is_down_without_code(self):
        res, _ = self.check(exc=httpx.ConnectError('refused'))
        data = res.json()
        self.assertEqual(res.status_code, 200)
        self.assertFalse(data['up'])
        self.assertIsNone(data['code'])
        self.assertEqual(data['ip'], '93.184.216.34')

    def test_timeout_reports_full_timeout(self):
        res, _ = self.check(exc=httpx.ReadTimeout('slow'))
        self.assertEqual(res.json()['ms'], 10000)

    def test_dns_failure_is_down_and_does_not_send_request(self):
        self.dns.side_effect = socket.gaierror
        res, send = self.check('nope.example.com')
        data = res.json()
        self.assertEqual(res.status_code, 200)
        self.assertFalse(data['up'])
        self.assertIsNone(data['ip'])
        send.assert_not_called()

    def test_private_resolution_is_blocked(self):
        self.dns.return_value = [(2, 1, 6, '', ('10.0.0.5', 0))]
        res, send = self.check('evil.example.com')
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.json(), {'error': 'blocked'})
        send.assert_not_called()

    def test_invalid_and_blocked_targets(self):
        for raw, error in (('', 'invalid'), ('not a url', 'invalid'), ('localhost', 'blocked'),
                           ('127.0.0.1', 'blocked'), ('example.com:8080', 'blocked')):
            res, send = self.check(raw)
            self.assertEqual((res.status_code, res.json()), (400, {'error': error}), raw)
            send.assert_not_called()
        self.assertEqual(self.client.post(CHECK, {}, format='json').status_code, 400)

    def test_works_with_expired_authorization_header(self):
        res = self.client.post(CHECK, {'target': 'localhost'}, format='json', HTTP_AUTHORIZATION='Bearer expired.token')
        self.assertEqual(res.status_code, 400)  # 401 emas: ommaviy endpoint

    def test_only_root_pages_are_recorded(self):
        self.check('example.com/some/path')
        self.assertEqual(PublicCheck.objects.count(), 0)
        self.check('example.com')
        check = PublicCheck.objects.get()
        self.assertEqual((check.host, check.up, check.status_code, check.response_time_ms, check.ip),
                         ('example.com', True, 200, 120, '93.184.216.34'))

    def test_ip_throttle(self):
        with mock.patch('rest_framework.throttling.ScopedRateThrottle.THROTTLE_RATES', {'public_check': '3/min'}):
            codes = [self.check()[0].status_code for _ in range(5)]
        self.assertEqual(codes, [200, 200, 200, 429, 429])

    @override_settings(PUBLIC_CHECK_HOST_LIMIT=2)
    def test_per_host_limit(self):
        codes = [self.check('example.com')[0].status_code for _ in range(3)]
        self.assertEqual(codes, [200, 200, 429])
        self.assertEqual(self.check('other.example.org')[0].status_code, 200)

    def test_geo_is_attached_when_available(self):
        place = {'cc': 'DE', 'city': 'Frankfurt', 'org': 'Hetzner'}
        with mock.patch('checker.views.geo.lookup', return_value=place):
            res, _ = self.check()
        self.assertEqual(res.json()['geo'], place)
        self.assertEqual(PublicCheck.objects.get().country, 'DE')


class BoardApiTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()

    def add(self, host, up=True, minutes_ago=0, ms=100, ip='1.2.3.4', code=None):
        check = PublicCheck.objects.create(
            host=host, up=up, status_code=code or (200 if up else 503), response_time_ms=ms, ip=ip, country='US', city='X'
        )
        PublicCheck.objects.filter(pk=check.pk).update(created_at=timezone.now() - timedelta(minutes=minutes_ago))

    def board(self):
        cache.clear()
        res = self.client.get(BOARD)
        self.assertEqual(res.status_code, 200)
        return res.json()

    def test_empty(self):
        data = self.board()
        self.assertEqual(data['list'], [])
        self.assertEqual(data['stats'], {'checks': 0, 'sites': 0, 'uptime': None, 'ms': None, 'down': 0})

    def test_stats_cover_last_24_hours_only(self):
        self.add('a.com', up=True, ms=100)
        self.add('a.com', up=True, ms=300, minutes_ago=5)
        self.add('b.com', up=False, ms=900)
        self.add('old.com', up=True, minutes_ago=60 * 30)  # 24 soatdan eski
        stats = self.board()['stats']
        self.assertEqual(stats, {'checks': 3, 'sites': 2, 'uptime': 67, 'ms': 200, 'down': 1})

    def test_list_order_down_first_then_most_checked(self):
        for i in range(3):
            self.add('popular.com', minutes_ago=i)
        self.add('rare.com')
        self.add('broken.com', up=False)
        hosts = [s['host'] for s in self.board()['list']]
        self.assertEqual(hosts, ['broken.com', 'popular.com', 'rare.com'])

    def test_site_entry_shape(self):
        self.add('a.com', up=True, minutes_ago=30)
        self.add('a.com', up=False, minutes_ago=20, ms=5000)
        self.add('a.com', up=False, minutes_ago=10, ms=5000)
        site = self.board()['list'][0]
        self.assertEqual(site['host'], 'a.com')
        self.assertEqual(site['count'], 3)
        self.assertEqual(site['server'], {'ip': '1.2.3.4', 'cc': 'US', 'city': 'X', 'org': None})
        self.assertEqual([h['up'] for h in site['history']], [False, False, True])  # yangisi birinchi
        # downSince — uzluksiz "ishlamayapti" seriyasining boshi (20 daqiqa oldin), epoch millisekundda
        self.assertAlmostEqual(site['downSince'] / 1000, (timezone.now() - timedelta(minutes=20)).timestamp(), delta=5)

    def test_recovered_site_has_no_down_since(self):
        self.add('a.com', up=False, minutes_ago=10)
        self.add('a.com', up=True, minutes_ago=1)
        site = self.board()['list'][0]
        self.assertIsNone(site['downSince'])
        self.assertEqual(self.board()['stats']['down'], 0)

    def test_history_and_list_are_capped(self):
        for i in range(15):
            self.add('a.com', minutes_ago=i)
        for i in range(12):
            self.add(f's{i}.com')
        data = self.board()
        self.assertEqual(len(data['list']), 10)
        self.assertEqual(len(data['list'][0]['history']), 12)

    def test_board_is_cached_briefly_and_new_check_refreshes_it(self):
        self.add('a.com')
        self.assertEqual(self.client.get(BOARD).json()['stats']['checks'], 1)
        self.add('b.com')
        self.assertEqual(self.client.get(BOARD).json()['stats']['checks'], 1)  # keshdan
        with mock.patch('monitors.validators.socket.getaddrinfo', return_value=PUBLIC_IP), \
                mock.patch('checker.views.send_request', return_value=Probe(200, 10, '93.184.216.34')):
            self.client.post(CHECK, {'target': 'c.com'}, format='json')
        self.assertEqual(self.client.get(BOARD).json()['stats']['checks'], 3)  # yangi tekshiruvdan keyin yangilanadi

    def test_public_without_auth(self):
        self.assertEqual(APIClient().get(BOARD).status_code, 200)
