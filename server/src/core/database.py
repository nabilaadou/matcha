from collections.abc import AsyncIterator

from fastapi import FastAPI, Request
from psycopg import AsyncConnection, Error as PsycopgError
from psycopg_pool import AsyncConnectionPool

from src.core.settings import get_settings
from src.exceptions.business import DatabaseConnectionFailed, DatabaseNotConfigured


class DatabaseLifespan:
    def __init__(self, app: FastAPI) -> None:
        self.app = app

    async def __aenter__(self) -> None:
        database_url = get_settings().database_url
        if database_url is None:
            return

        pool = AsyncConnectionPool(
            conninfo=database_url.get_secret_value(),
            kwargs={"connect_timeout": 5},
            min_size=1,
            max_size=5,
            timeout=5,
            open=False,
        )
        await pool.open()
        self.app.state.database_pool = pool

    async def __aexit__(self, *_exc_info: object) -> None:
        pool = getattr(self.app.state, "database_pool", None)
        if pool is not None:
            del self.app.state.database_pool
            await pool.close()


async def get_database_connection(request: Request) -> AsyncIterator[AsyncConnection]:
    pool = getattr(request.app.state, "database_pool", None)
    if pool is None:
        raise DatabaseNotConfigured

    try:
        async with pool.connection() as connection:
            yield connection
        
    except PsycopgError:
        raise DatabaseConnectionFailed from None
