import asyncio
import os
from collections.abc import Awaitable, Callable

import psycopg
from redis.asyncio import Redis
from redis.exceptions import RedisError


def query_postgres() -> None:
    with psycopg.connect(
        os.environ["DATABASE_URL"],
        connect_timeout=2,
        options="-c statement_timeout=1500",
    ) as db:
        db.execute("SELECT 1")


async def postgres() -> None:
    await asyncio.to_thread(query_postgres)


async def redis() -> None:
    async with Redis.from_url(os.environ["REDIS_URL"]) as client:
        await client.ping()


async def available(probe: Callable[[], Awaitable[None]]) -> bool:
    try:
        async with asyncio.timeout(2):
            await probe()
        return True
    except (OSError, KeyError, ValueError, psycopg.Error, RedisError):
        return False


async def dependencies() -> dict[str, bool]:
    database, cache = await asyncio.gather(available(postgres), available(redis))
    return {"postgres": database, "redis": cache}
