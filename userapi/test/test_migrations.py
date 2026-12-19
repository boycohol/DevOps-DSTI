import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy import URL

PROJECT = Path(__file__).parents[1]


def alembic(database_url: str, *arguments: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "alembic", *arguments],
        cwd=PROJECT,
        env=os.environ | {"DATABASE_URL": database_url},
        capture_output=True,
        text=True,
        timeout=30,
    )


def test_the_migrate_command_matches_the_structure_the_application_expects(
    migrated_database: URL,
) -> None:
    url = migrated_database.render_as_string(hide_password=False)

    upgrade = alembic(url, "upgrade", "head")
    check = alembic(url, "check")

    assert upgrade.returncode == 0, upgrade.stderr
    assert check.returncode == 0, check.stdout + check.stderr


def test_migrating_with_an_invalid_address_does_not_print_the_password() -> None:
    result = alembic("mysql://root:hunter2@db/users", "upgrade", "head")

    assert result.returncode != 0
    assert "database_url" in result.stderr
    assert "hunter2" not in result.stderr
