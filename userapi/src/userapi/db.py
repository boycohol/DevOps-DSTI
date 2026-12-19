from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError


class Database:
    """The application's connection to PostgreSQL. Creating it does not connect."""

    def __init__(self, url: str) -> None:
        # pool_pre_ping replaces connections that died while the database was away.
        self._engine = create_engine(url, pool_pre_ping=True, connect_args={"connect_timeout": 2})

    def is_reachable(self) -> bool:
        try:
            with self._engine.connect() as connection:
                connection.execute(text("SELECT 1"))
        except SQLAlchemyError:
            return False
        return True

    def close(self) -> None:
        self._engine.dispose()
