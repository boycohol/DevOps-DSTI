from alembic import context
from sqlalchemy import create_engine

from userapi.config import Settings
from userapi.models import Base

# Tests pass the address in; the command line reads it from the environment.
url = context.config.attributes.get("database_url") or Settings.from_environment().database_url

with create_engine(url).connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
