from alembic import context
from sqlalchemy import create_engine

from app.config import get_settings
from app.infrastructure import models  # noqa: F401  (registers tables)
from app.infrastructure.database import Base
from app.infrastructure.db_permissions import grant_runtime_permissions

# Migrations run as the schema owner, never as the application account.
settings = get_settings()
url = settings.owner_database_url

if context.is_offline_mode():
    context.configure(url=url, target_metadata=Base.metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    with create_engine(url).connect() as connection:
        context.configure(connection=connection, target_metadata=Base.metadata)
        with context.begin_transaction():
            context.run_migrations()
            # In the same transaction, so a new table is never left without its permissions.
            grant_runtime_permissions(connection, settings.postgres_app_user)
