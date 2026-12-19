from datetime import datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient

ADA = {
    "username": "ada",
    "email": "ada@example.com",
    "firstname": "Ada",
    "lastname": "Lovelace",
}
NEW_DETAILS = {"email": "countess@example.com", "firstname": "Augusta", "lastname": "King"}


def create(client: TestClient, **changes: str) -> dict[str, Any]:
    response = client.post("/users", json=ADA | changes)
    assert response.status_code == 201
    created: dict[str, Any] = response.json()
    return created


def time_of(user: dict[str, Any], field: str) -> datetime:
    return datetime.fromisoformat(user[field])


def test_replacing_stores_every_editable_field(client: TestClient) -> None:
    created = create(client)

    response = client.put("/users/ADA", json=NEW_DETAILS)

    assert response.status_code == 200
    replaced = response.json()
    assert replaced == created | NEW_DETAILS | {"updated_at": replaced["updated_at"]}
    assert time_of(replaced, "updated_at") > time_of(created, "updated_at")
    assert client.get("/users/ada").json() == replaced


@pytest.mark.parametrize("missing", list(NEW_DETAILS))
def test_replacing_requires_every_editable_field(client: TestClient, missing: str) -> None:
    created = create(client)
    body = {name: value for name, value in NEW_DETAILS.items() if name != missing}

    response = client.put("/users/ada", json=body)

    assert response.status_code == 422
    assert [error["loc"] for error in response.json()["detail"]] == [["body", missing]]
    assert client.get("/users/ada").json() == created


@pytest.mark.parametrize("field", list(NEW_DETAILS))
def test_a_partial_update_changes_only_the_field_sent(client: TestClient, field: str) -> None:
    created = create(client)

    response = client.patch("/users/Ada", json={field: NEW_DETAILS[field]})

    assert response.status_code == 200
    updated = response.json()
    assert updated == created | {field: NEW_DETAILS[field], "updated_at": updated["updated_at"]}
    assert time_of(updated, "updated_at") > time_of(created, "updated_at")
    assert client.get("/users/ada").json() == updated


def test_an_empty_partial_update_changes_only_the_last_updated_time(client: TestClient) -> None:
    created = create(client)

    response = client.patch("/users/ada", json={})

    assert response.status_code == 200
    updated = response.json()
    assert updated == created | {"updated_at": updated["updated_at"]}
    assert time_of(updated, "updated_at") > time_of(created, "updated_at")


@pytest.mark.parametrize("method", ["PUT", "PATCH"])
@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("username", "ada"),  # even the User's own
        ("username", "grace"),
        ("username", None),
        ("email", "nope"),
        ("email", None),
        ("firstname", ""),
        ("firstname", None),
        ("lastname", "a" * 101),
        ("lastname", None),
        ("created_at", "2000-01-01T00:00:00Z"),
    ],
)
def test_a_username_or_an_invalid_value_returns_422(
    client: TestClient, method: str, field: str, value: str | None
) -> None:
    created = create(client)

    response = client.request(method, "/users/ada", json=NEW_DETAILS | {field: value})

    assert response.status_code == 422
    assert [error["loc"] for error in response.json()["detail"]] == [["body", field]]
    assert client.get("/users/ada").json() == created


# The last two cannot be Usernames: a NUL byte, and the Kelvin sign that lowercases to "k".
@pytest.mark.parametrize("method", ["PUT", "PATCH"])
@pytest.mark.parametrize("username", ["grace", "a%00b", "%E2%84%AAim"])
def test_updating_an_unknown_username_returns_404_and_creates_nobody(
    client: TestClient, method: str, username: str
) -> None:
    kim = create(client, username="kim")

    # Kim's own Email: an unknown User is not found before it can conflict with anyone.
    body = NEW_DETAILS | {"email": kim["email"]}
    response = client.request(method, f"/users/{username}", json=body)

    assert response.status_code == 404
    assert response.json() == {"detail": "User not found"}
    assert client.get("/users").json() == {"items": [kim], "total": 1}


@pytest.mark.parametrize("method", ["PUT", "PATCH"])
@pytest.mark.parametrize("email", ["grace@example.com", "GRACE@Example.COM"])
def test_taking_another_users_email_returns_409(
    client: TestClient, method: str, email: str
) -> None:
    create(client, username="grace", email="grace@example.com")
    created = create(client)

    response = client.request(method, "/users/ada", json=NEW_DETAILS | {"email": email})

    assert response.status_code == 409
    assert response.json() == {"detail": "Email is already taken"}
    assert client.get("/users/ada").json() == created


@pytest.mark.parametrize("method", ["PUT", "PATCH"])
@pytest.mark.parametrize("email", ["ada@example.com", "ADA@Example.COM"])
def test_resending_a_users_own_email_succeeds(client: TestClient, method: str, email: str) -> None:
    create(client)

    response = client.request(method, "/users/ada", json=NEW_DETAILS | {"email": email})

    assert response.status_code == 200
    assert response.json()["firstname"] == "Augusta"


def test_a_deleted_user_is_gone(client: TestClient) -> None:
    create(client)
    grace = create(client, username="grace", email="grace@example.com")

    response = client.delete("/users/ADA")

    assert response.status_code == 204
    assert response.content == b""
    assert client.get("/users/ada").status_code == 404
    assert client.get("/users").json() == {"items": [grace], "total": 1}


@pytest.mark.parametrize("username", ["ada", "grace", "a%00b", "%E2%84%AAim"])
def test_deleting_a_user_who_is_not_there_returns_404(client: TestClient, username: str) -> None:
    create(client)
    kim = create(client, username="kim", email="kim@example.com")
    client.delete("/users/ada")

    response = client.delete(f"/users/{username}")

    assert response.status_code == 404
    assert response.json() == {"detail": "User not found"}
    assert client.get("/users").json() == {"items": [kim], "total": 1}


def test_the_username_and_email_of_a_deleted_user_can_be_used_again(client: TestClient) -> None:
    create(client)
    client.delete("/users/ada")

    create(client)
