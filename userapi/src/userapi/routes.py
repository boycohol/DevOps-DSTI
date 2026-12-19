from collections.abc import Iterator
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from sqlalchemy.orm import Session

from userapi import service
from userapi.db import Database
from userapi.metrics import Metrics
from userapi.models import User
from userapi.schemas import (
    NewUser,
    SearchTerm,
    UserChanges,
    UserDetails,
    UserPage,
    UserReplacement,
)

health = APIRouter(prefix="/health", tags=["health"])


users = APIRouter(prefix="/users", tags=["users"])
monitoring = APIRouter(tags=["monitoring"])


def database_session(request: Request) -> Iterator[Session]:
    database: Database = request.app.state.database
    yield from database.session()


DatabaseSession = Annotated[Session, Depends(database_session)]

NOT_FOUND: dict[int | str, dict[str, Any]] = {404: {"description": "No User has this Username"}}
TAKEN: dict[int | str, dict[str, Any]] = {
    409: {"description": "The Username or Email is already taken"}
}

DEFAULT_LIMIT = 20
MAX_LIMIT = 100
# The largest OFFSET that PostgreSQL accepts.
MAX_OFFSET = 2**63 - 1


def not_found() -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, "User not found")


@users.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=UserDetails,
    responses=TAKEN,
)
def create(details: NewUser, session: DatabaseSession) -> User:
    try:
        return service.create_user(session, details)
    except service.AlreadyTaken as taken:
        raise HTTPException(status.HTTP_409_CONFLICT, str(taken)) from None


@users.get("")
def browse(
    session: DatabaseSession,
    search: Annotated[
        SearchTerm, Query(description="Part of a Username, Email, first or last name")
    ] = "",
    limit: Annotated[int, Query(ge=1, le=MAX_LIMIT)] = DEFAULT_LIMIT,
    offset: Annotated[int, Query(ge=0, le=MAX_OFFSET)] = 0,
) -> UserPage:
    items, total = service.list_users(session, search, limit, offset)
    return UserPage.model_validate({"items": items, "total": total}, from_attributes=True)


@users.get(
    "/{username}",
    response_model=UserDetails,
    responses=NOT_FOUND,
)
def fetch(username: str, session: DatabaseSession) -> User:
    user = service.find_user(session, username)
    if user is None:
        raise not_found()
    return user


@users.put("/{username}", response_model=UserDetails, responses=NOT_FOUND | TAKEN)
def replace(username: str, details: UserReplacement, session: DatabaseSession) -> User:
    return apply_update(session, username, details)


@users.patch("/{username}", response_model=UserDetails, responses=NOT_FOUND | TAKEN)
def change(username: str, changes: UserChanges, session: DatabaseSession) -> User:
    return apply_update(session, username, changes)


def apply_update(session: Session, username: str, details: UserReplacement | UserChanges) -> User:
    try:
        user = service.update_user(session, username, details)
    except service.AlreadyTaken as taken:
        raise HTTPException(status.HTTP_409_CONFLICT, str(taken)) from None
    if user is None:
        raise not_found()
    return user


@users.delete("/{username}", status_code=status.HTTP_204_NO_CONTENT, responses=NOT_FOUND)
def remove(username: str, session: DatabaseSession) -> None:
    if not service.delete_user(session, username):
        raise not_found()


def printable(value: object) -> object:
    """Replaces the lone surrogates that JSON allows in text but UTF-8 cannot carry."""
    return value.encode(errors="replace").decode() if isinstance(value, str) else value


async def invalid_request(request: Request, error: Exception) -> JSONResponse:
    # FastAPI's own response repeats the rejected input, which may not be writable as JSON.
    assert isinstance(error, RequestValidationError)
    detail = [
        {
            "type": problem["type"],
            "loc": [printable(part) for part in problem["loc"]],
            "msg": printable(problem["msg"]),
        }
        for problem in error.errors()
    ]
    return JSONResponse({"detail": detail}, status.HTTP_422_UNPROCESSABLE_CONTENT)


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


# async and without the database, so it still answers when the database is down.
@monitoring.get(
    "/metrics",
    response_class=Response,
    responses={200: {"content": {CONTENT_TYPE_LATEST: {}}, "description": "Prometheus text"}},
)
async def publish_metrics(request: Request) -> Response:
    metrics: Metrics = request.app.state.metrics
    return Response(generate_latest(metrics.registry), media_type=CONTENT_TYPE_LATEST)
