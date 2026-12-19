from typing import Any

import pytest
from fastapi.testclient import TestClient


def add_user(client: TestClient, username: str, **details: str) -> dict[str, Any]:
    body = {
        "username": username,
        "email": f"{username}@example.com",
        "firstname": "Test",
        "lastname": "Person",
    } | details
    response = client.post("/users", json=body)
    assert response.status_code == 201
    created: dict[str, Any] = response.json()
    return created


def listed(client: TestClient, **params: str | int) -> tuple[list[str], int]:
    """The Usernames on the page and the total."""
    response = client.get("/users", params=params)
    assert response.status_code == 200
    body = response.json()
    return [user["username"] for user in body["items"]], body["total"]


def test_listing_returns_the_users_and_their_total(client: TestClient) -> None:
    ada = add_user(client, "ada")
    grace = add_user(client, "grace")

    response = client.get("/users")

    assert response.status_code == 200
    assert response.json() == {"items": [ada, grace], "total": 2}


def test_limit_and_offset_select_the_page(client: TestClient) -> None:
    for username in ["ada", "grace", "linus"]:
        add_user(client, username)

    assert listed(client, limit=2) == (["ada", "grace"], 3)
    assert listed(client, limit=2, offset=2) == (["linus"], 3)
    assert listed(client, offset=3) == ([], 3)


def test_pages_follow_username_order_without_repeats_or_gaps(client: TestClient) -> None:
    for username in ["linus", "ada", "margaret", "grace", "barbara"]:
        add_user(client, username)
    pages = [listed(client, limit=2, offset=offset)[0] for offset in (0, 2, 4)]

    assert pages == [["ada", "barbara"], ["grace", "linus"], ["margaret"]]


def test_a_page_holds_20_users_by_default_and_at_most_100(client: TestClient) -> None:
    for number in range(101):
        add_user(client, f"user{number:03}")

    assert len(listed(client)[0]) == 20
    assert len(listed(client, limit=100)[0]) == 100
    assert listed(client)[1] == 101


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("limit", "0"),
        ("limit", "101"),
        ("limit", "ten"),
        ("offset", "-1"),
        ("offset", "1.5"),
        # One more than PostgreSQL can count to.
        ("offset", "9223372036854775808"),
    ],
)
def test_an_invalid_limit_or_offset_returns_422(client: TestClient, name: str, value: str) -> None:
    response = client.get("/users", params={name: value})

    assert response.status_code == 422
    assert [error["loc"] for error in response.json()["detail"]] == [["query", name]]


@pytest.mark.parametrize(
    ("term", "found"),
    [
        ("race", "grace"),  # Username
        ("NAVY.example", "grace"),  # Email
        ("ugus", "ada"),  # first name
        ("OVELA", "ada"),  # last name
    ],
)
def test_search_finds_part_of_any_field_in_any_letter_case(
    client: TestClient, term: str, found: str
) -> None:
    add_user(client, "ada", firstname="Augusta", lastname="Lovelace")
    add_user(client, "grace", email="hopper@navy.example.com", lastname="Hopper")

    assert listed(client, search=term) == ([found], 1)


def test_search_narrows_the_total_as_well_as_the_page(client: TestClient) -> None:
    add_user(client, "ada", lastname="Byron")
    add_user(client, "allegra", lastname="Byron")
    add_user(client, "grace")

    assert listed(client, search="byron", limit=1, offset=1) == (["allegra"], 2)


# Each would match more Users, or none, if the database read it as part of a pattern.
@pytest.mark.parametrize("term", ["%", "_", "\\", "/"])
def test_pattern_characters_in_a_search_are_ordinary_text(client: TestClient, term: str) -> None:
    add_user(client, "ada")
    add_user(client, "grace", lastname=f"Hop{term}per")

    assert listed(client, search=term) == (["grace"], 1)


@pytest.mark.parametrize("term", ["nobody", "' OR 1=1 --"])
def test_a_search_without_matches_returns_an_empty_list(client: TestClient, term: str) -> None:
    add_user(client, "ada")

    response = client.get("/users", params={"search": term})

    assert response.status_code == 200
    assert response.json() == {"items": [], "total": 0}


def test_a_search_term_the_database_cannot_hold_returns_422(client: TestClient) -> None:
    response = client.get("/users", params={"search": "a\x00b"})

    assert response.status_code == 422
    assert [error["loc"] for error in response.json()["detail"]] == [["query", "search"]]
