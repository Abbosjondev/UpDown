import hmac
import json
import logging

from aiogram import Bot, Dispatcher, types
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.client.telegram import TelegramAPIServer
from aiogram.enums import ParseMode
from django.conf import settings
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt

from .handlers import router as bot_router

logger = logging.getLogger(__name__)

dp = Dispatcher()
dp.include_router(bot_router)


def make_bot() -> Bot:
    session = AiohttpSession(api=TelegramAPIServer.from_base(settings.TELEGRAM_API_URL))
    return Bot(
        token=settings.BOT_TOKEN,
        session=session,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )


@csrf_exempt
async def telegram_webhook(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)

    expected = settings.TELEGRAM_WEBHOOK_SECRET
    if not expected:
        logger.error('TELEGRAM_WEBHOOK_SECRET is\'nt set.')
        return JsonResponse({'error': 'Webhook is not configured'}, status=503)
    received = request.headers.get('X-Telegram-Bot-Api-Secret-Token', '')
    if not hmac.compare_digest(received.encode(), expected.encode()):
        return JsonResponse({'error': 'Forbidden'}, status=403)

    try:
        update = types.Update.model_validate(json.loads(request.body))
    except (ValueError, TypeError):
        return JsonResponse({'error': 'Invalid update'}, status=400)

    bot = make_bot()
    try:
        await dp.feed_update(bot, update)
    except Exception:
        logger.exception('Error has occured while working with UPDATE')
    finally:
        await bot.session.close()
    return JsonResponse({'status': 'ok'})
