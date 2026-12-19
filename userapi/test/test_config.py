import pytest
from pydantic import ValidationError

from userapi.config import Settings

URL = "postgresql+psycopg://user:secret@db.example:5432/userapi"


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("PORT", "DATABASE_URL"):
        monkeypatch.delenv(name, raising=False)


def test_port_defaults_to_3000(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", URL)

    assert Settings.from_environment().port == 3000


def test_port_and_database_address_come_from_the_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DATABASE_URL", URL)
    monkeypatch.setenv("PORT", "8123")

    settings = Settings.from_environment()

    assert settings.port == 8123
    assert settings.database_url == URL


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("PORT", "http"),
        ("PORT", ""),
        ("PORT", "0"),
        ("PORT", "65536"),
        ("DATABASE_URL", None),
        ("DATABASE_URL", ""),
        ("DATABASE_URL", "not a url"),
        ("DATABASE_URL", "sqlite:///users.db"),
        ("DATABASE_URL", "postgresql://user:secret@db.example/userapi"),
        ("DATABASE_URL", "postgresql+psycopg://user:secret@db.example:port/userapi"),
        ("DATABASE_URL", "postgresql+psycopg://user:secret@db.example:5432"),
        ("DATABASE_URL", "postgresql+psycopg://user:secret@db.example:99999/userapi"),
        ("DATABASE_URL", "postgresql+psycopg://user:secret@db.example/userapi?colour=red"),
    ],
)
def test_invalid_settings_are_rejected_by_name(
    monkeypatch: pytest.MonkeyPatch, name: str, value: str | None
) -> None:
    monkeypatch.setenv("DATABASE_URL", URL)
    if value is None:
        monkeypatch.delenv(name)
    else:
        monkeypatch.setenv(name, value)

    with pytest.raises(ValidationError) as rejected:
        Settings.from_environment()

    assert [error["loc"] for error in rejected.value.errors()] == [(name.lower(),)]
