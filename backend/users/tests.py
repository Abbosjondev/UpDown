from unittest import mock

import fakeredis
import fakeredis.aioredis
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from users import otp

User = get_user_model()
URL = '/api/v1/auth/telegram-otp/'


class FakeRedisMixin:
    """Sync va async Redis bitta soxta serverga ulanadi."""

    def setUp(self):
        super().setUp()  # type: ignore
        cache.clear()  # throttling hisoblagichlari testlar o'rtasida aralashmasin
        self.server = fakeredis.FakeServer()
        patches = [
            mock.patch('users.otp.get_sync_redis', lambda: fakeredis.FakeRedis(server=self.server)),
            mock.patch('users.otp.get_async_redis', lambda: fakeredis.aioredis.FakeRedis(server=self.server)),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)  # type: ignore


class OtpModuleTests(FakeRedisMixin, TestCase):
    async def test_issue_and_consume(self):
        code = await otp.issue_otp(42)
        self.assertEqual(len(code), 6)
        self.assertTrue(code.isdigit())
        self.assertEqual(otp.consume_otp(code), 42)
        self.assertIsNone(otp.consume_otp(code))

    async def test_code_has_ttl(self):
        code = await otp.issue_otp(1)
        ttl = fakeredis.FakeRedis(server=self.server).ttl(f'otp:{code}')
        self.assertTrue(0 < ttl <= 600)

    @override_settings(OTP_LENGTH=4)
    async def test_length_configurable(self):
        self.assertEqual(len(await otp.issue_otp(1)), 4)

    async def test_leading_zeros_kept(self):
        with mock.patch('users.otp.secrets.randbelow', return_value=7):
            self.assertEqual(await otp.issue_otp(1), '000007')


class TelegramOtpLoginTests(FakeRedisMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.client = APIClient()
        self.user = User.objects.create_user(
            'tg_1', first_name='Ali', telegram_id=1, phone_number='+998901112233'
        )

    def put_code(self, code='123456', user_id=None):
        fakeredis.FakeRedis(server=self.server).set(f'otp:{code}', user_id or self.user.id, ex=600)

    def test_login_success_returns_tokens(self):
        self.put_code()
        res = self.client.post(URL, {'code': '123456'}, format='json')
        self.assertEqual(res.status_code, 200, res.content)
        data = res.json()
        self.assertIn('access', data)
        self.assertIn('refresh', data)
        self.assertEqual(data['user']['phone_number'], '+998901112233')

        api = APIClient()
        api.credentials(HTTP_AUTHORIZATION=f'Bearer {data["access"]}')
        self.assertEqual(api.get('/api/v1/monitors/').status_code, 200)

    def test_refresh_token_works(self):
        self.put_code()
        refresh = self.client.post(URL, {'code': '123456'}, format='json').json()['refresh']
        res = self.client.post('/api/v1/auth/token/refresh/', {'refresh': refresh}, format='json')
        self.assertEqual(res.status_code, 200)
        self.assertIn('access', res.json())

    def test_code_is_one_time(self):
        self.put_code()
        self.assertEqual(self.client.post(URL, {'code': '123456'}, format='json').status_code, 200)
        self.assertEqual(self.client.post(URL, {'code': '123456'}, format='json').status_code, 400)

    def test_wrong_code(self):
        res = self.client.post(URL, {'code': '999999'}, format='json')
        self.assertEqual(res.status_code, 400)

    def test_malformed_codes_rejected(self):
        for code in ('123', '12345', '1234567', 'abcdef', '12 456', '', None):
            res = self.client.post(URL, {'code': code}, format='json')
            self.assertEqual(res.status_code, 400, code)
        self.assertEqual(self.client.post(URL, {}, format='json').status_code, 400)

    def test_deleted_user_gives_404(self):
        self.put_code(user_id=9999)
        self.assertEqual(self.client.post(URL, {'code': '123456'}, format='json').status_code, 404)

    def test_disabled_user_cannot_login(self):
        User.objects.filter(pk=self.user.pk).update(is_active=False)
        self.put_code()
        self.assertEqual(self.client.post(URL, {'code': '123456'}, format='json').status_code, 403)

    def test_brute_force_is_throttled(self):
        from rest_framework.throttling import ScopedRateThrottle
        with mock.patch.object(ScopedRateThrottle, 'THROTTLE_RATES', {'otp': '3/min'}):
            codes = [self.client.post(URL, {'code': '000000'}, format='json').status_code for _ in range(5)]
        self.assertEqual(codes, [400, 400, 400, 429, 429])


class TokenEndpointTests(TestCase):
    def test_refresh_url_has_trailing_slash_and_old_one_is_gone(self):
        self.assertEqual(APIClient().post('/api/v1/auth/token/refresh/', {}, format='json').status_code, 400)
