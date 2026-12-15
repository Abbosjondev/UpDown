import socket
from unittest import mock

import httpx
from django.test import SimpleTestCase, override_settings

from monitors import net
from monitors.validators import DnsError, PrivateAddressError, UnsafeURLError, resolve_public_ips


def dns(*ips):
    return mock.patch(
        'monitors.validators.socket.getaddrinfo',
        return_value=[(socket.AF_INET6 if ':' in ip else socket.AF_INET, 1, 6, '', (ip, 0)) for ip in ips],
    )


def transport(handler):
    return mock.patch('monitors.net._transport', return_value=httpx.MockTransport(handler))


@override_settings(CHECKER_USER_AGENT='UpDownBot/1.0')
class SendRequestTests(SimpleTestCase):
    def test_connects_to_validated_ip_and_keeps_original_host(self):
        seen = []
        with dns('93.184.216.34'), transport(lambda r: seen.append(r) or httpx.Response(204)):
            probe = net.send_request('GET', 'https://example.com:8443/health?a=1', timeout=5)
        (request,) = seen
        self.assertEqual((probe.status_code, probe.ip), (204, '93.184.216.34'))
        self.assertEqual(str(request.url), 'https://93.184.216.34:8443/health?a=1')
        self.assertEqual(request.headers['host'], 'example.com:8443')
        self.assertEqual(request.extensions['sni_hostname'], 'example.com')

    def test_ipv6_address_is_bracketed(self):
        seen = []
        with dns('2606:4700::1111'), transport(lambda r: seen.append(r) or httpx.Response(200)):
            net.send_request('GET', 'https://example.com/')
        self.assertEqual((seen[0].url.host, seen[0].url.port), ('2606:4700::1111', None))  # 443 — standart port

    def test_user_headers_override_defaults(self):
        seen = []
        with dns('93.184.216.34'), transport(lambda r: seen.append(r) or httpx.Response(200)):
            net.send_request('GET', 'http://example.com/', headers={'User-Agent': 'mine', 'X-Key': 'v'})
        self.assertEqual(seen[0].headers['user-agent'], 'mine')
        self.assertEqual(seen[0].headers['x-key'], 'v')

    def test_private_addresses_are_never_contacted(self):
        called = []
        for ip in ('127.0.0.1', '10.0.0.1', '169.254.169.254', '::1', '::ffff:127.0.0.1', '64:ff9b::7f00:1', 'fe80::1'):
            with dns(ip), transport(lambda r: called.append(r) or httpx.Response(200)):
                with self.assertRaises(PrivateAddressError, msg=ip):
                    net.send_request('GET', 'http://example.com/')
        self.assertEqual(called, [])

    def test_mixed_answer_with_one_private_ip_is_rejected(self):
        with dns('93.184.216.34', '10.0.0.1'):
            with self.assertRaises(PrivateAddressError):
                resolve_public_ips('example.com', 80)

    def test_dns_failure(self):
        with mock.patch('monitors.validators.socket.getaddrinfo', side_effect=socket.gaierror):
            with self.assertRaises(DnsError):
                net.send_request('GET', 'http://nope.invalid/')
        self.assertTrue(issubclass(DnsError, UnsafeURLError))

    def test_ipv4_is_tried_first(self):
        with dns('2606:4700::1111', '93.184.216.34'):
            self.assertEqual(resolve_public_ips('example.com', 443), ['93.184.216.34', '2606:4700::1111'])

    def test_falls_back_to_next_ip_when_connection_fails(self):
        attempts = []

        def handler(request):
            attempts.append(request.url.host)
            if request.url.host == '93.184.216.34':
                raise httpx.ConnectError('refused')
            return httpx.Response(200)

        with dns('93.184.216.34', '2606:4700::1111'), transport(handler):
            probe = net.send_request('GET', 'https://example.com/')
        self.assertEqual(attempts, ['93.184.216.34', '2606:4700::1111'])
        self.assertEqual(probe.ip, '2606:4700::1111')

    def test_connect_error_is_raised_when_every_ip_fails(self):
        def handler(request):
            raise httpx.ConnectError('refused')

        with dns('93.184.216.34'), transport(handler):
            with self.assertRaises(httpx.ConnectError):
                net.send_request('GET', 'https://example.com/')

    def test_other_errors_are_not_retried(self):
        attempts = []

        def handler(request):
            attempts.append(1)
            raise httpx.ReadTimeout('slow')

        with dns('93.184.216.34', '93.184.216.35'), transport(handler):
            with self.assertRaises(httpx.ReadTimeout):
                net.send_request('GET', 'http://example.com/')
        self.assertEqual(len(attempts), 1)

    def test_no_ssl_info_for_plain_http_or_mock(self):
        with dns('93.184.216.34'), transport(lambda r: httpx.Response(200)):
            self.assertIsNone(net.send_request('GET', 'http://example.com/').ssl_days)
            self.assertIsNone(net.send_request('GET', 'https://example.com/').ssl_days)

    def test_ssl_days_computed_from_certificate(self):
        import time

        not_after = time.strftime('%b %d %H:%M:%S %Y GMT', time.gmtime(time.time() + 40 * 86400 + 3600))
        ssl_object = mock.Mock()
        ssl_object.getpeercert.return_value = {'notAfter': not_after}
        stream = mock.Mock()
        stream.get_extra_info.return_value = ssl_object
        response = mock.Mock(extensions={'network_stream': stream})
        self.assertEqual(net._ssl_days(response), 40)

    def test_ssl_days_is_none_when_unavailable(self):
        self.assertIsNone(net._ssl_days(mock.Mock(extensions={})))
        stream = mock.Mock()
        stream.get_extra_info.side_effect = RuntimeError
        self.assertIsNone(net._ssl_days(mock.Mock(extensions={'network_stream': stream})))
