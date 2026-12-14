import uvicorn
from fastapi import FastAPI, HTTPException
from starlette.middleware.sessions import SessionMiddleware

from src.auth.routers.auth import router as auth_router
from src.core.settings import get_settings

app = FastAPI()

settings = get_settings()

app.add_middleware(
    SessionMiddleware,
    secret_key=settings.session_secret_key.get_secret_value(),
    max_age=15 * 60,
    path="/auth",
    same_site="lax",
    https_only=True,
)

app.include_router(auth_router)


def main() -> None:
    uvicorn.run(app)
