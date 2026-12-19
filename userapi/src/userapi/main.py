from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from userapi.config import Settings
from userapi.db import Database
from userapi.routes import health


def create_app(settings: Settings) -> FastAPI:
    database = Database(settings.database_url)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        yield
        database.close()

    app = FastAPI(title="User API", lifespan=lifespan)
    app.state.database = database
    app.include_router(health)
    return app
