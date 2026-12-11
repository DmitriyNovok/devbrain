from fastapi import FastAPI

from app.api.ask import router as ask_router
from app.api.health import router as health_router
from app.api.pages import router as pages_router


def create_app() -> FastAPI:
    """Собирает приложение и подключает роутеры."""
    application = FastAPI(title="DevBrain", version="0.1.0")
    application.include_router(health_router)
    application.include_router(ask_router)
    application.include_router(pages_router)
    return application


app = create_app()
