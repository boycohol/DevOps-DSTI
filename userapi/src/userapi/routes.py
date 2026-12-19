from fastapi import APIRouter, Request, Response, status

from userapi.db import Database

health = APIRouter(prefix="/health", tags=["health"])


# async, so it still answers when slow database calls have filled the thread pool.
@health.get("/live")
async def live() -> dict[str, str]:
    return {"status": "live"}


@health.get("/ready", responses={503: {"description": "The database is unreachable"}})
async def ready(request: Request, response: Response) -> dict[str, str]:
    database: Database = request.app.state.database
    if await database.is_reachable():
        return {"status": "ready"}
    response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return {"status": "not ready"}
