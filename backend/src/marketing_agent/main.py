from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from marketing_agent.infrastructure.api.routes import auth, campaigns, health, marketing
from marketing_agent.infrastructure.config.settings import get_settings
from marketing_agent.infrastructure.persistence.database import init_database


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_database()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.app_name, lifespan=lifespan)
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
    app.include_router(auth.router, prefix="/api")
    app.include_router(marketing.router, prefix="/api")
    app.include_router(campaigns.router, prefix="/api")
    return app


app = create_app()
