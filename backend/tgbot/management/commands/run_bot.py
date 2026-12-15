import asyncio

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from tgbot.views import dp, make_bot


class Command(BaseCommand):
    help = 'Telegram botni polling rejimida ishga tushiradi (lokal sinov uchun)'

    def handle(self, *args, **options):
        if not settings.BOT_TOKEN:
            raise CommandError('BOT_TOKEN .env da berilmagan.')
        asyncio.run(self._run())

    async def _run(self):
        bot = make_bot()
        await bot.delete_webhook(drop_pending_updates=True)
        self.stdout.write(self.style.SUCCESS('Bot ishga tushdi (Ctrl+C - to\'xtatish)'))
        try:
            await dp.start_polling(bot)
        finally:
            await bot.session.close()
