from psycopg.errors import UniqueViolation
from pydantic import TypeAdapter, ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from userapi.models import EMAIL_CONSTRAINT, USERNAME_CONSTRAINT, User
from userapi.schemas import NewUser, Username

FIELD_FOR_CONSTRAINT = {USERNAME_CONSTRAINT: "Username", EMAIL_CONSTRAINT: "Email"}


class AlreadyTaken(Exception):
    """Another User has this Username or Email."""


def create_user(session: Session, details: NewUser) -> User:
    user = User(**details.model_dump())
    session.add(user)
    # No check beforehand: only the database can decide between simultaneous requests.
    try:
        session.commit()
    except IntegrityError as error:
        if isinstance(error.orig, UniqueViolation):
            field = FIELD_FOR_CONSTRAINT[str(error.orig.diag.constraint_name)]
            raise AlreadyTaken(f"{field} is already taken") from None
        raise
    return user


def find_user(session: Session, username: str) -> User | None:
    # Something that breaks the rules cannot name a User, and may not be storable to compare.
    try:
        canonical = TypeAdapter(Username).validate_python(username)
    except ValidationError:
        return None
    return session.scalars(select(User).where(User.username == canonical)).one_or_none()
