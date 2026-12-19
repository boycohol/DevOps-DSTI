import os
from collections.abc import Iterator
from pathlib import Path

import psycopg
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from proxy import DatabaseProxy
from sqlalchemy import URL, make_url

from userapi.config import Settings
from userapi.main import create_app

DEFAULT_TEST_DATABASE_URL = "postgresql+psycopg://userapi:userapi@localhost:5432/userapi_test"


@pytest.fixture(scope="session")
def database_url() -> URL:
    """The test database, created if missing. The suite may erase anything in it."""
    url = make_url(os.environ.get("TEST_DATABASE_URL", DEFAULT_TEST_DATABASE_URL))
    name = url.database
    # A guard against pointing the tests at development data.
    if not name or not name.endswith("_test"):
        pytest.exit(f"TEST_DATABASE_URL must name a database ending in _test, not {name!r}")
    admin_url = url.set(drivername="postgresql", database="postgres")
    with psycopg.connect(admin_url.render_as_string(hide_password=False), autocommit=True) as conn:
        if not conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", (name,)).fetchone():
            conn.execute(psycopg.sql.SQL("CREATE DATABASE {}").format(psycopg.sql.Identifier(name)))
    return url


ALEMBIC_INI = Path(__file__).parents[1] / "alembic.ini"


@pytest.fixture(scope="session")
def migrated_database(database_url: URL) -> URL:
    """The test database, emptied and then built by the migrations alone."""
    admin_url = database_url.set(drivername="postgresql")
    with psycopg.connect(admin_url.render_as_string(hide_password=False)) as conn:
        conn.execute("DROP SCHEMA public CASCADE")
        conn.execute("CREATE SCHEMA public")
    config = Config(ALEMBIC_INI)
    config.attributes["database_url"] = database_url.render_as_string(hide_password=False)
    command.upgrade(config, "head")
    return database_url


def client_for(url: URL) -> Iterator[TestClient]:
    settings = Settings(database_url=url.render_as_string(hide_password=False))
    with TestClient(create_app(settings)) as client:
        yield client


@pytest.fixture
def empty_database(migrated_database: URL) -> URL:
    """The migrated test database with no Users in it."""
    admin_url = migrated_database.set(drivername="postgresql")
    with psycopg.connect(admin_url.render_as_string(hide_password=False)) as conn:
        conn.execute("TRUNCATE users")
    return migrated_database


@pytest.fixture
def client(empty_database: URL) -> Iterator[TestClient]:
    yield from client_for(empty_database)


@pytest.fixture
def proxy(database_url: URL) -> Iterator[DatabaseProxy]:
    proxy = DatabaseProxy(database_url.host or "localhost", database_url.port or 5432)
    proxy.start()
    yield proxy
    proxy.stop()


@pytest.fixture
def proxied_client(empty_database: URL, proxy: DatabaseProxy) -> Iterator[TestClient]:
    """A client of an application whose database can be taken away."""
    yield from client_for(empty_database.set(host="127.0.0.1", port=proxy.port))
