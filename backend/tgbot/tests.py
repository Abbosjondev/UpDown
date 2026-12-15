import json
from types import SimpleNamespace
from unittest import mock

import fakeredis
import fakeredis.aioredis
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import AsyncClient, TestCase, TransactionTestCase, override_settings

from monitors.models import Monitor
from tgbot import handlers
from tgbot.services import PhoneBelongsToAnotherAccount, link_or_create_user, normalize_phone

User = get_user_model()

SECRET = 'test-secret'
WEBHOOK = '/api/v1/bot/webhook/'


def start_update(user_id=5, text='/start'):
    return {
        'update_id': 1,
        'message': {
            'message_id': 1,
            'date': 1700000000,
            'chat': {'id': user_id, 'type': 'private'},
            'from': {'id': user_id, 'is_bot': False, 'first_name': 'Ali'},
            'text': text,
            'entities': [{'type': 'bot_command', 'offset': 0, 'length': len(text)}],
        },
    }


@override_settings(TELEGRAM_WEBHOOK_SECRET=SECRET, BOT_TOKEN='123456:ABCDEF')
class WebhookTests(TransactionTestCase):
    def setUp(self):
        self.client = AsyncClient()
        p = mock.patch('tgbot.views.dp.feed_update', new=mock.AsyncMock())
        self.feed = p.start()
        self.addCleanup(p.stop)

    async def post(self, body=None, secret=SECRET, raw=None):
        headers = {'X-Telegram-Bot-Api-Secret-Token': secret} if secret is not None else {}
        return await self.client.post(
            WEBHOOK, data=raw if raw is not None else json.dumps(body or start_update()),
            content_type='application/json', headers=headers,
        )

    async def test_valid_secret_is_processed(self):
        res = await self.post()
        self.assertEqual(res.status_code, 200)
        self.feed.assert_awaited_once()

    async def test_missing_or_wrong_secret_rejected(self):
        for secret in (None, '', 'wrong'):
            res = await self.post(secret=secret)
            self.assertEqual(res.status_code, 403, secret)
        self.feed.assert_not_awaited()

    @override_settings(TELEGRAM_WEBHOOK_SECRET='')
    async def test_rejects_everything_if_secret_not_configured(self):
        res = await self.post(secret='')
        self.assertEqual(res.status_code, 503)
        self.feed.assert_not_awaited()

    async def test_get_not_allowed(self):
        self.assertEqual((await self.client.get(WEBHOOK)).status_code, 405)

    async def test_garbage_body_is_400(self):
        self.assertEqual((await self.post(raw='not json')).status_code, 400)
        self.assertEqual((await self.post(raw='{"foo": 1}')).status_code, 400)

    async def test_handler_crash_still_returns_200(self):
        # Aks holda Telegram shu update ni cheksiz qayta yuboradi.
        self.feed.side_effect = RuntimeError('boom')
        self.assertEqual((await self.post()).status_code, 200)


class LinkUserTests(TestCase):
    def test_normalize_phone(self):
        self.assertEqual(normalize_phone('998901112233'), '+998901112233')
        self.assertEqual(normalize_phone('+998901112233'), '+998901112233')

    def test_creates_user_with_unusable_password(self):
        user = link_or_create_user(5, '998901112233', 'Ali')
        self.assertEqual(user.username, 'tg_5')
        self.assertEqual(user.phone_number, '+998901112233')
        self.assertTrue(user.is_bot_active)
        self.assertFalse(user.has_usable_password())

    def test_idempotent(self):
        a = link_or_create_user(5, '998901112233', 'Ali')
        b = link_or_create_user(5, '+998901112233', 'Ali')
        self.assertEqual(a.pk, b.pk)
        self.assertEqual(User.objects.count(), 1)

    def test_telegram_username_never_collides(self):
        User.objects.create_user('ali', password='x')
        user = link_or_create_user(5, '998901112233', 'Ali')
        self.assertEqual(user.username, 'tg_5')

    def test_phone_of_other_telegram_account_rejected(self):
        link_or_create_user(5, '998901112233', 'Ali')
        with self.assertRaises(PhoneBelongsToAnotherAccount):
            link_or_create_user(6, '998901112233', 'Vali')

    def test_admin_created_user_is_linked_by_phone(self):
        existing = User.objects.create_user('manager', password='x', phone_number='+998901112233')
        user = link_or_create_user(5, '998901112233', 'Ali')
        self.assertEqual(user.pk, existing.pk)
        self.assertEqual(user.telegram_id, 5)

    def test_existing_telegram_user_without_phone_gets_phone(self):
        User.objects.create_user('tg_5', telegram_id=5, password='x')
        user = link_or_create_user(5, '998901112233', 'Ali')
        self.assertEqual(user.phone_number, '+998901112233')
        self.assertEqual(User.objects.count(), 1)


class HandlerTests(TransactionTestCase):
    def setUp(self):
        cache.clear()
        self.server = fakeredis.FakeServer()
        p = mock.patch('users.otp.get_async_redis', lambda: fakeredis.aioredis.FakeRedis(server=self.server))
        p.start()
        self.addCleanup(p.stop)

    def message(self, user_id=5, contact_user_id=None, phone='998901112233'):
        msg = SimpleNamespace(
            from_user=SimpleNamespace(id=user_id, first_name='Ali', username='ali'),
            contact=SimpleNamespace(phone_number=phone, user_id=contact_user_id or user_id) if phone else None,
            answer=mock.AsyncMock(),
        )
        return msg

    async def test_start_unknown_user_asks_for_contact(self):
        msg = self.message(phone=None)
        await handlers.handle_start(msg)
        kwargs = msg.answer.call_args.kwargs
        self.assertTrue(kwargs['reply_markup'].keyboard[0][0].request_contact)

    async def test_contact_creates_user_and_sends_code(self):
        msg = self.message()
        await handlers.handle_contact(msg)
        user = await User.objects.aget(telegram_id=5)
        text = msg.answer.call_args.args[0]
        code = text.split('<code>')[1].split('</code>')[0]
        self.assertEqual(int(fakeredis.FakeRedis(server=self.server).get(f'otp:{code}')), user.id)

    async def test_start_for_known_user_sends_code_directly(self):
        await User.objects.acreate(username='tg_5', telegram_id=5, phone_number='+998901112233')
        msg = self.message(phone=None)
        await handlers.handle_start(msg)
        self.assertIn('<code>', msg.answer.call_args.args[0])
        self.assertTrue((await User.objects.aget(telegram_id=5)).is_bot_active)

    async def test_someone_elses_contact_rejected(self):
        msg = self.message(contact_user_id=999)
        await handlers.handle_contact(msg)
        self.assertFalse(await User.objects.filter(telegram_id=5).aexists())
        self.assertNotIn('<code>', msg.answer.call_args.args[0])

    async def test_phone_owned_by_another_account(self):
        await User.objects.acreate(username='tg_6', telegram_id=6, phone_number='+998901112233')
        msg = self.message(user_id=5)
        await handlers.handle_contact(msg)
        self.assertFalse(await User.objects.filter(telegram_id=5).aexists())
        self.assertNotIn('<code>', msg.answer.call_args.args[0])

    async def test_disabled_user_gets_no_code(self):
        await User.objects.acreate(username='tg_5', telegram_id=5, phone_number='+998901112233', is_active=False)
        msg = self.message(phone=None)
        await handlers.handle_start(msg)
        self.assertNotIn('<code>', msg.answer.call_args.args[0])

    async def test_status_command_escapes_html(self):
        user = await User.objects.acreate(username='tg_5', telegram_id=5)
        await Monitor.objects.acreate(
            name='<script>', url='https://a.com', schedule='* * * * *', owner=user, last_status='DOWN'
        )
        msg = self.message(phone=None)
        await handlers.handle_status(msg)
        text = msg.answer.call_args.args[0]
        self.assertIn('🔴', text)
        self.assertIn('&lt;script&gt;', text)
        self.assertNotIn('<script>', text)

    async def test_block_and_unblock_toggle_flag(self):
        await User.objects.acreate(username='tg_5', telegram_id=5, is_bot_active=True)
        event = SimpleNamespace(from_user=SimpleNamespace(id=5))
        await handlers.on_user_blocked(event)
        self.assertFalse((await User.objects.aget(telegram_id=5)).is_bot_active)
        await handlers.on_user_unblocked(event)
        self.assertTrue((await User.objects.aget(telegram_id=5)).is_bot_active)
