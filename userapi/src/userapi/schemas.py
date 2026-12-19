from datetime import datetime
from typing import Annotated

from email_validator import validate_email
from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints

# ASCII only, and checked before lowercasing so that lookalike letters are not folded in.
USERNAME_PATTERN = r"^[A-Za-z][A-Za-z0-9_]{2,29}$"


def normalized_email(value: str) -> str:
    # Only the syntax: looking up the domain would make tests and startup need the network.
    return validate_email(value, check_deliverability=False).normalized


Username = Annotated[str, StringConstraints(pattern=USERNAME_PATTERN), AfterValidator(str.lower)]
Email = Annotated[str, AfterValidator(normalized_email)]
# PostgreSQL cannot store the NUL character, or compare with it.
NO_NUL_PATTERN = r"^[^\x00]*$"
Name = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=100, pattern=NO_NUL_PATTERN),
]
SearchTerm = Annotated[str, StringConstraints(pattern=NO_NUL_PATTERN)]


class NewUser(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: Username
    email: Email
    firstname: Name
    lastname: Name


class UserReplacement(BaseModel):
    """Every editable field. A Username is not one, so sending it is rejected."""

    model_config = ConfigDict(extra="forbid")

    email: Email
    firstname: Name
    lastname: Name


class UserChanges(BaseModel):
    """Any of the editable fields. A field left out stays as it is."""

    model_config = ConfigDict(extra="forbid")

    # The empty strings only stand for "not sent": defaults are not validated, so a client
    # that sends null or "" is still rejected.
    email: Email = Field(default_factory=str)
    firstname: Name = Field(default_factory=str)
    lastname: Name = Field(default_factory=str)


class UserDetails(BaseModel):
    """A stored User. It repeats the fields so that reading never re-applies the input rules."""

    model_config = ConfigDict(from_attributes=True)

    username: str
    email: str
    firstname: str
    lastname: str
    created_at: datetime
    updated_at: datetime


class UserPage(BaseModel):
    items: list[UserDetails]
    total: int
