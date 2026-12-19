import json
import socket
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from proxy import DatabaseProxy

from userapi.config import Settings
from userapi.main import create_app

ADA = {
    "username": "ada",
    "email": "ada@example.com",
    "firstname": "Ada",
    "lastname": "Lovelace",
}


def test_creating_a_user_returns_its_details_and_times(client: TestClient) -> None:
    response = client.post("/users", json=ADA)

    assert response.status_code == 201
    body = response.json()
    created_at = datetime.fromisoformat(body.pop("created_at"))
    updated_at = datetime.fromisoformat(body.pop("updated_at"))
    assert body == ADA
    assert created_at == updated_at
    assert created_at.utcoffset() is not None


def test_invalid_input_returns_422_with_a_reason_for_each_field(client: TestClient) -> None:
    response = client.post("/users", json={"username": "1", "email": "nope", "firstname": ""})

    assert response.status_code == 422
    reasons = {error["loc"][-1]: error["msg"] for error in response.json()["detail"]}
    assert set(reasons) == {"username", "email", "firstname", "lastname"}
    assert all(reasons.values())


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        ({"email": "other@example.com"}, "Username"),
        ({"email": "other@example.com", "username": "ADA"}, "Username"),
        ({"username": "grace"}, "Email"),
        ({"username": "grace", "email": "ADA@Example.COM"}, "Email"),
    ],
)
def test_a_duplicate_username_or_email_returns_409(
    client: TestClient, changes: dict[str, str], field: str
) -> None:
    client.post("/users", json=ADA)

    response = client.post("/users", json=ADA | changes)

    assert response.status_code == 409
    assert response.json() == {"detail": f"{field} is already taken"}


def test_simultaneous_creation_of_the_same_user_has_exactly_one_success(
    client: TestClient,
) -> None:
    attempts = 10
    start = threading.Barrier(attempts)

    def create(_: int) -> int:
        start.wait(timeout=5)
        return client.post("/users", json=ADA).status_code

    with ThreadPoolExecutor(attempts) as pool:
        statuses = list(pool.map(create, range(attempts)))

    assert sorted(statuses) == [201] + [409] * (attempts - 1)


@pytest.mark.parametrize("username", ["ada", "ADA", "Ada"])
def test_a_user_is_fetched_by_username_in_any_letter_case(
    client: TestClient, username: str
) -> None:
    created = client.post("/users", json=ADA).json()

    response = client.get(f"/users/{username}")

    assert response.status_code == 200
    assert response.json() == created


# The last two cannot be Usernames: a NUL byte, and the Kelvin sign that lowercases to "k".
@pytest.mark.parametrize("username", ["grace", "a%00b", "%E2%84%AAim"])
def test_an_unknown_username_returns_404(client: TestClient, username: str) -> None:
    client.post("/users", json=ADA | {"username": "kim"})

    response = client.get(f"/users/{username}")

    assert response.status_code == 404
    assert response.json() == {"detail": "User not found"}


# JSON that parses but holds values which cannot be written back out in an error response.
@pytest.mark.parametrize(
    ("member", "loc"),
    [
        (r'"firstname": "\ud800"', ["body", "firstname"]),
        (r'"username": "\ud800"', ["body", "username"]),
        (r'"email": "ada@ex\ud800.com"', ["body", "email"]),
        ('"lastname": NaN', ["body", "lastname"]),
        ('"lastname": 1e999', ["body", "lastname"]),
        ('"age": NaN', ["body", "age"]),
        # Pydantic leaves a key it cannot represent out of the location.
        (r'"\ud800": 1', ["body"]),
    ],
)
def test_input_that_cannot_be_echoed_still_returns_422(
    client: TestClient, member: str, loc: list[str]
) -> None:
    # A repeated key replaces the earlier one, so each case breaks one field.
    body = json.dumps(ADA)[:-1] + ", " + member + "}"

    response = client.post("/users", content=body, headers={"content-type": "application/json"})

    assert response.status_code == 422
    assert [error["loc"] for error in response.json()["detail"]] == [loc]


def test_users_are_served_again_after_the_database_restarts(
    proxy: DatabaseProxy, proxied_client: TestClient
) -> None:
    proxied_client.post("/users", json=ADA)

    proxy.stop()
    proxy.start()

    assert proxied_client.get("/users/ada").status_code == 200


@pytest.mark.parametrize(("options", "limit"), [("", 10), ("?connect_timeout=2", 4)])
def test_a_request_gives_up_on_a_database_that_never_answers(options: str, limit: int) -> None:
    with socket.create_server(("127.0.0.1", 0)) as silent:
        url = f"postgresql+psycopg://u:p@127.0.0.1:{silent.getsockname()[1]}/userapi_test{options}"
        app = create_app(Settings(database_url=url))
        with TestClient(app, raise_server_exceptions=False) as client:
            # So that an unlimited wait fails this test instead of hanging it.
            rescue = threading.Timer(15, silent.close)
            rescue.start()
            started = time.monotonic()

            assert client.get("/users/ada").status_code == 500
            assert time.monotonic() - started < limit

            rescue.cancel()
