from collections.abc import Iterator
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from userapi import service
from userapi.db import Database
from userapi.models import User
from userapi.schemas import NewUser, UserDetails

health = APIRouter(prefix="/health", tags=["health"])


users = APIRouter(prefix="/users", tags=["users"])


def database_session(request: Request) -> Iterator[Session]:
    database: Database = request.app.state.database
    yield from database.session()


DatabaseSession = Annotated[Session, Depends(database_session)]


@users.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=UserDetails,
    responses={409: {"description": "The Username or Email is already taken"}},
)
def create(details: NewUser, session: DatabaseSession) -> User:
    try:
        return service.create_user(session, details)
    except service.AlreadyTaken as taken:
        raise HTTPException(status.HTTP_409_CONFLICT, str(taken)) from None


@users.get(
    "/{username}",
    response_model=UserDetails,
    responses={404: {"description": "No User has this Username"}},
)
def fetch(username: str, session: DatabaseSession) -> User:
    user = service.find_user(session, username)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    return user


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
