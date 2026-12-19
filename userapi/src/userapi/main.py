from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError

from userapi.config import Settings
from userapi.db import Database
from userapi.metrics import MeasureRequests, Metrics
from userapi.routes import health, invalid_request, monitoring, users


def create_app(settings: Settings) -> FastAPI:
    app = FastAPI(title="User API")
    app.state.database = Database(settings.database_url)
    app.state.metrics = Metrics()
    app.add_middleware(MeasureRequests, metrics=app.state.metrics)
    app.add_exception_handler(RequestValidationError, invalid_request)
    app.include_router(health)
    app.include_router(users)
    app.include_router(monitoring)
    return app
