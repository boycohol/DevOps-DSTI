from collections.abc import Iterator
from contextlib import contextmanager

from psycopg.errors import UniqueViolation
from pydantic import TypeAdapter, ValidationError
from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from userapi.models import EMAIL_CONSTRAINT, USERNAME_CONSTRAINT, User
from userapi.schemas import NewUser, UserChanges, Username, UserReplacement

FIELD_FOR_CONSTRAINT = {USERNAME_CONSTRAINT: "Username", EMAIL_CONSTRAINT: "Email"}


class AlreadyTaken(Exception):
    """Another User has this Username or Email."""


@contextmanager
def reporting_duplicates() -> Iterator[None]:
    """Turns the database's refusal of a second Username or Email into AlreadyTaken."""
    try:
        yield
    except IntegrityError as error:
        if isinstance(error.orig, UniqueViolation):
            field = FIELD_FOR_CONSTRAINT[str(error.orig.diag.constraint_name)]
            raise AlreadyTaken(f"{field} is already taken") from None
        raise


def canonical_username(username: str) -> str | None:
    """The stored form, or None for text that breaks the rules and so names no User."""
    # Such text may not even be storable, so it must not reach a query.
    try:
        return TypeAdapter(Username).validate_python(username)
    except ValidationError:
        return None


def create_user(session: Session, details: NewUser) -> User:
    user = User(**details.model_dump())
    session.add(user)
    # No check beforehand: only the database can decide between simultaneous requests.
    with reporting_duplicates():
        session.commit()
    return user


def find_user(session: Session, username: str) -> User | None:
    canonical = canonical_username(username)
    if canonical is None:
        return None
    return session.scalars(select(User).where(User.username == canonical)).one_or_none()


def update_user(
    session: Session, username: str, changes: UserReplacement | UserChanges
) -> User | None:
    """Stores the fields that were sent. None if no User has this Username."""
    canonical = canonical_username(username)
    if canonical is None:
        return None
    # One statement, so a User deleted at the same moment is simply not found.
    statement = (
        update(User)
        .where(User.username == canonical)
        .values(**changes.model_dump(exclude_unset=True), updated_at=func.now())
        .returning(User)
    )
    with reporting_duplicates():
        user = session.scalars(statement).one_or_none()
    if user is not None:
        # Keeps the returned values: a reload after the commit could find the User deleted.
        session.expunge(user)
    session.commit()
    return user


def delete_user(session: Session, username: str) -> bool:
    """False if no User has this Username."""
    canonical = canonical_username(username)
    if canonical is None:
        return False
    statement = delete(User).where(User.username == canonical).returning(User.id)
    deleted = session.scalars(statement).one_or_none()
    session.commit()
    return deleted is not None


def list_users(session: Session, search: str, limit: int, offset: int) -> tuple[list[User], int]:
    """One page of the Users matching the search, and how many match in all."""
    query = select(User)
    if search:
        fields = (User.username, User.email, User.firstname, User.lastname)
        # autoescape keeps "%" and "_" in the term from acting as wildcards.
        query = query.where(or_(*(field.icontains(search, autoescape=True) for field in fields)))
    total = session.scalars(select(func.count()).select_from(query.subquery())).one()
    # Usernames are unique, so this order is complete.
    page = session.scalars(query.order_by(User.username).limit(limit).offset(offset))
    return list(page), total
