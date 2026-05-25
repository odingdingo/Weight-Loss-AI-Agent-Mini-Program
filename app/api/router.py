from fastapi import APIRouter

from app.domains.auth.router import router as auth_router
from app.domains.chat.router import router as chat_router
from app.domains.diet.router import router as diet_router
from app.domains.health_conditions.router import router as health_conditions_router
from app.domains.health_logs.router import router as health_logs_router
from app.domains.profile.router import router as profile_router
from app.domains.reports.router import router as reports_router
from app.domains.workout.router import router as workout_router
from app.rag.router import router as rag_router

api_router = APIRouter()
api_router.include_router(auth_router)
api_router.include_router(profile_router)
api_router.include_router(health_conditions_router)
api_router.include_router(health_logs_router)
api_router.include_router(diet_router)
api_router.include_router(workout_router)
api_router.include_router(chat_router)
api_router.include_router(rag_router)
api_router.include_router(reports_router)
