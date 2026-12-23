from fastapi import APIRouter

from src.profile.routers import activity, interest, location, picture, profile

router = APIRouter()
router.include_router(profile.router)
router.include_router(interest.router)
router.include_router(location.router)
router.include_router(picture.router)
router.include_router(activity.router)
