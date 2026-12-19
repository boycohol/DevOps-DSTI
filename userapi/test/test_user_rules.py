import pytest
from pydantic import ValidationError

from userapi.schemas import NewUser

ADA = {
    "username": "ada",
    "email": "ada@example.com",
    "firstname": "Ada",
    "lastname": "Lovelace",
}


@pytest.mark.parametrize("username", ["abc", "a" * 30, "a_1", "Ada_L0velace"])
def test_usernames_that_follow_the_rules_are_stored_in_lowercase(username: str) -> None:
    assert NewUser.model_validate(ADA | {"username": username}).username == username.lower()


@pytest.mark.parametrize("name", ["A", "a" * 100, "Jean-Luc", "O'Brien", "Nguyễn"])
def test_names_of_1_to_100_characters_are_accepted(name: str) -> None:
    user = NewUser.model_validate(ADA | {"firstname": name, "lastname": name})

    assert (user.firstname, user.lastname) == (name, name)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("username", "ab"),
        ("username", "a" * 31),
        ("username", "1ada"),
        ("username", "_ada"),
        ("username", "ada-l"),
        ("username", "ada l"),
        ("username", " ada"),
        ("username", "ada\n"),
        ("username", "adé"),
        ("username", "\u212ada"),  # the Kelvin sign, which lowercases to an ordinary k
        ("username", None),
        ("email", ""),
        ("email", "ada"),
        ("email", "ada@"),
        ("email", "ada@localhost"),
        ("email", "Ada <ada@example.com>"),
        ("email", "a" * 250 + "@example.com"),
        ("firstname", ""),
        ("firstname", "   "),
        ("firstname", "a" * 101),
        ("firstname", "Ad\x00a"),
        ("firstname", 7),
        ("lastname", ""),
        ("lastname", "a" * 101),
    ],
)
def test_values_that_break_a_rule_are_rejected_by_field(field: str, value: object) -> None:
    with pytest.raises(ValidationError) as rejected:
        NewUser.model_validate(ADA | {field: value})

    assert [error["loc"] for error in rejected.value.errors()] == [(field,)]


@pytest.mark.parametrize("field", list(ADA))
def test_every_field_is_required(field: str) -> None:
    with pytest.raises(ValidationError) as rejected:
        NewUser.model_validate({name: value for name, value in ADA.items() if name != field})

    assert [error["loc"] for error in rejected.value.errors()] == [(field,)]


def test_unknown_fields_are_rejected() -> None:
    with pytest.raises(ValidationError) as rejected:
        NewUser.model_validate(ADA | {"password": "secret"})

    assert [error["loc"] for error in rejected.value.errors()] == [("password",)]
