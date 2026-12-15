import secrets

import redis
import redis.asyncio as aioredis
from django.conf import settings


def _key(code: str) -> str:
    return f'otp:{code}'


def get_sync_redis() -> redis.Redis:
    return redis.from_url(settings.REDIS_URL)


def get_async_redis() -> aioredis.Redis:
    return aioredis.from_url(settings.REDIS_URL)


def _random_code() -> str:
    length = settings.OTP_LENGTH
    return str(secrets.randbelow(10 ** length)).zfill(length)


async def issue_otp(user_id: int) -> str:
    client = get_async_redis()
    try:
        while True:
            code = _random_code()
            if await client.set(_key(code), user_id, ex=settings.OTP_TTL_SECONDS, nx=True):
                return code
    finally:
        await client.aclose()


def consume_otp(code: str) -> int | None:
    client = get_sync_redis()
    try:
        value = client.getdel(_key(code))
    finally:
        client.close()
    if value is None:
        return None
    return int(value)
