import html

from aiogram import F, Router, types
from aiogram.filters import KICKED, MEMBER, ChatMemberUpdatedFilter, Command, CommandStart
from aiogram.types import KeyboardButton, ReplyKeyboardMarkup, ReplyKeyboardRemove
from asgiref.sync import sync_to_async
from django.conf import settings
from django.contrib.auth import get_user_model

from monitors.models import Monitor
from users.otp import issue_otp

from .services import PhoneBelongsToAnotherAccount, link_or_create_user

User = get_user_model()
router = Router()

STATUS_EMOJI = {
    Monitor.MonitorStatus.UP: '🟢',
    Monitor.MonitorStatus.DOWN: '🔴',
    Monitor.MonitorStatus.PENDING: '⚪',
}


def contact_keyboard() -> ReplyKeyboardMarkup:
    button = [[KeyboardButton(text='Raqamni yuborish', request_contact=True)]]
    return ReplyKeyboardMarkup(keyboard=button, resize_keyboard=True, one_time_keyboard=True)


async def ask_for_contact(message: types.Message) -> None:
    await message.answer(
        'Tizimga kirish uchun telefon raqamingizni tasdiqlang.\n\n'
        'Pastdagi «Raqamni yuborish» tugmasini bosing.',
        reply_markup=contact_keyboard(),
    )


async def send_code(message: types.Message, user) -> None:
    code = await issue_otp(user.id)
    minutes = settings.OTP_TTL_SECONDS // 60
    await message.answer(
        f'Sizning bir martalik kodingiz: <code>{code}</code>\n\n'
        f'<i>Kod faqat {minutes} daqiqa amal qiladi.</i>',
        reply_markup=ReplyKeyboardRemove(),
    )


@router.message(CommandStart())
async def handle_start(message: types.Message):
    if message.from_user is None:
        return
    user = await User.objects.filter(telegram_id=message.from_user.id).afirst()
    if not user or not user.phone_number:
        await ask_for_contact(message)
        return
    if not user.is_active:
        await message.answer('Sizning akkauntingiz bloklangan.')
        return

    await User.objects.filter(id=user.id).aupdate(is_bot_active=True)
    await send_code(message, user)


@router.message(F.contact)
async def handle_contact(message: types.Message):
    if message.from_user is None or message.contact is None:
        return
    contact = message.contact
    telegram_id = message.from_user.id

    if contact.user_id != telegram_id:
        await ask_for_contact(message)
        return

    try:
        user = await sync_to_async(link_or_create_user)(
            telegram_id=telegram_id,
            phone=contact.phone_number,
            first_name=message.from_user.first_name or '',
        )
    except PhoneBelongsToAnotherAccount:
        await message.answer(
            'Bu telefon raqami boshqa Telegram akkauntga bog\'langan.',
            reply_markup=ReplyKeyboardRemove(),
        )
        return

    if not user.is_active:
        await message.answer('Sizning akkauntingiz bloklangan.', reply_markup=ReplyKeyboardRemove())
        return

    await send_code(message, user)


@router.message(Command('status'))
async def handle_status(message: types.Message):
    if message.from_user is None:
        return
    user = await User.objects.filter(telegram_id=message.from_user.id).afirst()
    if not user:
        await ask_for_contact(message)
        return

    monitors = [m async for m in Monitor.objects.filter(owner=user).order_by('name')]
    if not monitors:
        await message.answer('Sizda hali monitorlar yo\'q.')
        return

    lines = [
        f'{STATUS_EMOJI.get(m.last_status, "⚪")} <b>{html.escape(m.name)}</b> — {html.escape(m.url)}'
        for m in monitors
    ]
    await message.answer('\n'.join(lines))


@router.message(Command('help'))
async def handle_help(message: types.Message):
    await message.answer(
        '/start — kirish uchun bir martalik kod olish\n'
        '/status — monitorlaringiz holati\n'
        '/help — yordam'
    )


@router.my_chat_member(ChatMemberUpdatedFilter(member_status_changed=KICKED))
async def on_user_blocked(event: types.ChatMemberUpdated):
    await User.objects.filter(telegram_id=event.from_user.id).aupdate(is_bot_active=False)


@router.my_chat_member(ChatMemberUpdatedFilter(member_status_changed=MEMBER))
async def on_user_unblocked(event: types.ChatMemberUpdated):
    await User.objects.filter(telegram_id=event.from_user.id).aupdate(is_bot_active=True)
