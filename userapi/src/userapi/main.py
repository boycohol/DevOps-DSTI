from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError

from userapi.config import Settings
from userapi.db import Database
from userapi.routes import health, invalid_request, users


def create_app(settings: Settings) -> FastAPI:
    app = FastAPI(title="User API")
    app.state.database = Database(settings.database_url)
    app.add_exception_handler(RequestValidationError, invalid_request)
    app.include_router(health)
    app.include_router(users)
    return app
