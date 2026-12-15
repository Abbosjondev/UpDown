import httpx
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = 'Telegram bot uchun webhook manzilini o\'rnatadi'

    def add_arguments(self, parser):
        parser.add_argument('url', help='To\'liq HTTPS manzil, masalan https://example.com/api/v1/bot/webhook/')

    def handle(self, *args, **options):
        if not settings.BOT_TOKEN:
            raise CommandError('BOT_TOKEN .env da berilmagan.')
        if not settings.TELEGRAM_WEBHOOK_SECRET:
            raise CommandError('TELEGRAM_WEBHOOK_SECRET .env da berilmagan (tasodifiy uzun satr yozing).')
        if not options['url'].startswith('https://'):
            raise CommandError('Telegram faqat HTTPS webhook manzillarini qabul qiladi.')

        response = httpx.post(
            f'{settings.TELEGRAM_API_URL}/bot{settings.BOT_TOKEN}/setWebhook',
            json={
                'url': options['url'],
                'secret_token': settings.TELEGRAM_WEBHOOK_SECRET,
                'allowed_updates': ['message', 'my_chat_member'],
                'drop_pending_updates': True,
            },
            timeout=15,
        )
        data = response.json()
        if not data.get('ok'):
            raise CommandError(f'Telegram xatosi: {data}')
        self.stdout.write(self.style.SUCCESS(f'Webhook o\'rnatildi: {options["url"]}'))
