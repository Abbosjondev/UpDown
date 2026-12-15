from datetime import datetime

from celery.schedules import crontab

from config.celery import app as celery_app

DEFAULT_SCHEDULE = '* * * * *'


def parse_schedule(expr: str) -> crontab:
    parts = (expr or '').split()
    if len(parts) != 5:
        raise ValueError('Cron ifoda aniq 5 ta maydondan iborat bo\'lishi kerak (masalan: */5 * * * *).')
    return crontab(*parts, app=celery_app)


def is_due(expr: str, last_checked_at: datetime | None) -> bool:
    if last_checked_at is None:
        return True
    try:
        schedule = parse_schedule(expr)
    except ValueError:
        schedule = parse_schedule(DEFAULT_SCHEDULE)
    # Celery soat/kun maydonlarini berilgan datetime ning O'Z vaqt zonasida hisoblaydi (DB dan UTC keladi),
    # shuning uchun avval jadval zonasiga (settings.CELERY_TIMEZONE, standart Asia/Tashkent) o'tkazamiz.
    return schedule.is_due(last_checked_at.astimezone(schedule.tz)).is_due
