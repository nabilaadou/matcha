from fastapi import APIRouter

from src.auth.routers import email_password, oauth, sessions

router = APIRouter(prefix="/auth", tags=["auth"])
router.include_router(oauth.router)
router.include_router(email_password.router)
router.include_router(sessions.router)
