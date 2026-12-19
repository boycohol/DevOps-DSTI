import os
import socket
import subprocess
import sys
import time

import httpx2
import pytest
from sqlalchemy import URL

COMMAND = [sys.executable, "-m", "userapi"]


def free_port() -> int:
    with socket.create_server(("127.0.0.1", 0)) as server:
        return int(server.getsockname()[1])


def test_one_command_serves_on_the_configured_port(database_url: URL) -> None:
    port = free_port()
    environment = os.environ | {
        "PORT": str(port),
        "DATABASE_URL": database_url.render_as_string(hide_password=False),
    }
    with subprocess.Popen(COMMAND, env=environment) as process:
        try:
            deadline = time.monotonic() + 15
            while True:
                try:
                    response = httpx2.get(f"http://127.0.0.1:{port}/health/ready")
                    break
                except httpx2.ConnectError:
                    assert process.poll() is None, "the application stopped during startup"
                    assert time.monotonic() < deadline, "the application never listened"
                    time.sleep(0.1)
            assert response.status_code == 200
            assert "swagger-ui" in httpx2.get(f"http://127.0.0.1:{port}/docs").text
        finally:
            process.terminate()


@pytest.mark.parametrize(
    ("name", "value"), [("PORT", "http"), ("DATABASE_URL", "mysql://root:hunter2@db/users")]
)
def test_invalid_settings_stop_startup_naming_the_setting(name: str, value: str) -> None:
    environment = os.environ | {
        "DATABASE_URL": "postgresql+psycopg://u:p@localhost/userapi",
        name: value,
    }

    result = subprocess.run(COMMAND, env=environment, capture_output=True, text=True, timeout=30)

    assert result.returncode == 1
    assert f"{name}:" in result.stderr
    assert "Traceback" not in result.stderr
    assert "hunter2" not in result.stderr
