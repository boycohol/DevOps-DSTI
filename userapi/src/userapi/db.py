import asyncio
from typing import Any

import psycopg
from sqlalchemy import create_engine

# Seconds a readiness probe waits before calling the database unreachable.
PROBE_TIMEOUT = 3


class Database:
    """The application's connection to PostgreSQL. Creating it does not connect."""

    def __init__(self, url: str) -> None:
        engine = create_engine(url)
        _, self._parameters = engine.dialect.create_connect_args(engine.url)
        self._probes: set[asyncio.Task[bool]] = set()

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
