from typing import Self

from psycopg import ProgrammingError
from psycopg.conninfo import make_conninfo
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import make_url
from sqlalchemy.exc import ArgumentError


class Settings(BaseSettings):
    """Everything the application reads from the environment."""

    # Keeps a rejected value, which may contain a password, out of tracebacks.
    model_config = SettingsConfigDict(hide_input_in_errors=True)

    database_url: str
    port: int = Field(default=3000, ge=1, le=65535)

    @field_validator("database_url")
    @classmethod
    def must_name_a_postgresql_database(cls, value: str) -> str:
        expected = "must look like postgresql+psycopg://user:password@host:5432/database"
        try:
            url = make_url(value)
        except (ArgumentError, ValueError):
            raise ValueError(expected) from None
        if url.drivername != "postgresql+psycopg" or not url.database:
            raise ValueError(expected)
        if url.port is not None and not 1 <= url.port <= 65535:
            raise ValueError("port must be between 1 and 65535")
        try:
            make_conninfo("", **{name: str(value) for name, value in url.query.items()})
        except ProgrammingError:
            raise ValueError("has an option that PostgreSQL does not know") from None
        return value

    @classmethod
    def from_environment(cls) -> Self:
        # model_validate({}) reads the environment without mypy asking for database_url.
        return cls.model_validate({})
