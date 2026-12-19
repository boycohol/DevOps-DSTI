import socket
import time

from fastapi.testclient import TestClient
from proxy import DatabaseProxy

from userapi.config import Settings
from userapi.main import create_app


def test_application_is_live(client: TestClient) -> None:
    assert client.get("/health/live").status_code == 200


def test_application_is_ready_when_the_database_is_reachable(client: TestClient) -> None:
    assert client.get("/health/ready").status_code == 200


def test_application_is_live_but_not_ready_without_a_database(
    proxy: DatabaseProxy, proxied_client: TestClient
) -> None:
    proxy.stop()

    assert proxied_client.get("/health/ready").status_code == 503
    assert proxied_client.get("/health/live").status_code == 200


def test_application_becomes_ready_again_without_a_restart(
    proxy: DatabaseProxy, proxied_client: TestClient
) -> None:
    assert proxied_client.get("/health/ready").status_code == 200

    proxy.stop()
    assert proxied_client.get("/health/ready").status_code == 503

    proxy.start()
    assert proxied_client.get("/health/ready").status_code == 200


def test_live_check_never_contacts_the_database(
    proxy: DatabaseProxy, proxied_client: TestClient
) -> None:
    proxied_client.get("/health/live")

    assert proxy.connections == 0


def test_not_ready_when_the_database_accepts_connections_but_never_answers() -> None:
    with socket.create_server(("127.0.0.1", 0)) as silent:
        url = f"postgresql+psycopg://u:p@127.0.0.1:{silent.getsockname()[1]}/userapi_test"
        with TestClient(create_app(Settings(database_url=url))) as client:
            started = time.monotonic()

            assert client.get("/health/ready").status_code == 503
            assert time.monotonic() - started < 5
