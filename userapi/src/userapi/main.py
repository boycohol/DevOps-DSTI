from fastapi import FastAPI

from userapi.config import Settings
from userapi.db import Database
from userapi.routes import health, users


def create_app(settings: Settings) -> FastAPI:
    app = FastAPI(title="User API")
    app.state.database = Database(settings.database_url)
    app.include_router(health)
    app.include_router(users)
    return app
