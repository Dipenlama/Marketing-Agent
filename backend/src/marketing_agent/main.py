from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from marketing_agent.infrastructure.api.routes import health, marketing
from marketing_agent.infrastructure.config.settings import get_settings


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.app_name)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(health.router)
    app.include_router(marketing.router, prefix="/api")
    return app


app = create_app()
