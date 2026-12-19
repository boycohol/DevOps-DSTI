import asyncio
from collections.abc import Iterator
from typing import Any

import psycopg
from sqlalchemy import create_engine, make_url
from sqlalchemy.orm import Session

# Seconds a readiness probe waits before calling the database unreachable.
PROBE_TIMEOUT = 3
# Seconds a request waits for a new connection. libpq would otherwise wait for minutes.
DEFAULT_OPTIONS = {"connect_timeout": 5}


class Database:
    """The application's connection to PostgreSQL. Creating it does not connect."""

    def __init__(self, url: str) -> None:
        # pre_ping replaces pooled connections that a database restart has broken.
        # A connect_timeout in the address wins over ours.
        options = {} if "connect_timeout" in make_url(url).query else DEFAULT_OPTIONS
        self._engine = create_engine(url, pool_pre_ping=True, connect_args=options)
        _, self._parameters = self._engine.dialect.create_connect_args(self._engine.url)
        self._probes: set[asyncio.Task[bool]] = set()

    def session(self) -> Iterator[Session]:
        with Session(self._engine) as session:
            yield session

    async def is_reachable(self) -> bool:
        probe = asyncio.create_task(self._probe())
        # The set keeps a reference to a probe that is still cleaning up after its timeout.
        self._probes.add(probe)
        probe.add_done_callback(self._probes.discard)
        done, _ = await asyncio.wait({probe}, timeout=PROBE_TIMEOUT)
        if not done:
            probe.cancel()
            return False
        return probe.result()

    async def _probe(self) -> bool:
        # A new connection each time: a pooled one to a frozen server can block without limit.
        parameters: dict[str, Any] = {**self._parameters, "connect_timeout": 2, "autocommit": True}
        try:
            async with await psycopg.AsyncConnection.connect(**parameters) as connection:
                await connection.execute("SELECT 1")
        except psycopg.Error:
            return False
        return True
