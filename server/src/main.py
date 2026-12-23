from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI
from redis.asyncio import Redis
from starlette.middleware.cors import CORSMiddleware
from starlette.middleware.sessions import SessionMiddleware

from src.auth.routers.auth import router as auth_router
from src.core.database import DatabaseLifespan
from src.core.settings import get_settings
from src.exceptions.business import BusinessError
from src.exceptions.handlers import handle_business_error
from src.user.routers.interest import router as interest_router
from src.user.routers.location import router as location_router
from src.user.routers.picture import router as picture_router
from src.user.routers.profile import router as profile_router

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    redis = Redis.from_url(
        get_settings().redis_url.get_secret_value(), socket_connect_timeout=2, socket_timeout=2
    )
    async with DatabaseLifespan(app), redis:
        app.state.redis = redis
        try:
            yield
        finally:
            del app.state.redis


app = FastAPI(lifespan=lifespan)

settings = get_settings()

app.add_middleware(
    CORSMiddleware,
    allow_origins=[str(settings.client_url).rstrip("/")],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(
    SessionMiddleware,
    secret_key=settings.session_secret_key.get_secret_value(),
    max_age=15 * 60,
    path="/auth",
    same_site="lax",
    https_only=True,
)

app.include_router(auth_router)
app.include_router(profile_router)
app.include_router(interest_router)
app.include_router(location_router)
app.include_router(picture_router)
app.add_exception_handler(BusinessError, handle_business_error)


def main() -> None:
    uvicorn.run(app)
