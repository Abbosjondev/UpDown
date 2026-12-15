from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction

User = get_user_model()


class PhoneBelongsToAnotherAccount(Exception):
    pass

def normalize_phone(phone: str) -> str:
    phone = phone.strip()
    return phone if phone.startswith('+') else f'+{phone}'


@transaction.atomic
def link_or_create_user(telegram_id: int, phone: str, first_name: str) -> 'User':
    phone = normalize_phone(phone)

    user = User.objects.filter(telegram_id=telegram_id).first()
    if user:
        if not user.phone_number:
            if User.objects.filter(phone_number=phone).exclude(pk=user.pk).exists():
                raise PhoneBelongsToAnotherAccount
            user.phone_number = phone
        user.is_bot_active = True
        user.save()
        return user

    existing = User.objects.filter(phone_number=phone).first()
    if existing:
        if existing.telegram_id and existing.telegram_id != telegram_id:
            raise PhoneBelongsToAnotherAccount
        existing.telegram_id = telegram_id
        existing.is_bot_active = True
        existing.save()
        return existing

    try:
        with transaction.atomic():
            user = User(
                username=f'tg_{telegram_id}',
                first_name=first_name or '',
                telegram_id=telegram_id,
                phone_number=phone,
                is_bot_active=True,
            )
            user.set_unusable_password()
            user.save()
    except IntegrityError:
        user = User.objects.get(telegram_id=telegram_id)
    return user
