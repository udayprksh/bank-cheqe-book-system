import os
from contextlib import contextmanager
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.config import Settings, get_settings

# Tests use their own database. Set before the application reads its settings.
os.environ["POSTGRES_DB"] = f"{Settings().postgres_db.removesuffix('_test')}_test"
os.environ["APP_ENV"] = "development"

from app.db_setup import create_accounts  # noqa: E402
from app.infrastructure.database import get_session  # noqa: E402
from app.main import create_app  # noqa: E402
from app.seed import seed_demo  # noqa: E402

ALEMBIC_INI = Path(__file__).resolve().parents[1] / "alembic.ini"
APP_HEADERS = {"X-Requested-With": "cheque-app"}


@pytest.fixture(scope="session", autouse=True)
def migrated_database():
    # Start empty: end-to-end runs also use this database and leave rows behind.
    rebuild_database()


def rebuild_database() -> None:
    """Empty the test database. Rolling back is not used: it is refused once a job was reprinted."""
    name = get_settings().postgres_db
    assert name.endswith("_test"), f"Refusing to empty {name}"
    engine = create_engine(get_settings().admin_database_url)
    with engine.begin() as connection:
        connection.execute(text("DROP SCHEMA public CASCADE"))
        connection.execute(text("CREATE SCHEMA public"))
    engine.dispose()
    create_accounts()
    command.upgrade(Config(ALEMBIC_INI), "head")


@contextmanager
def elevated(db):
    """Act as the administrator, to arrange data or to attack it past the account permissions."""
    db.execute(text("RESET ROLE"))
    try:
        yield db
        db.flush()
    finally:
        _restrict(db)


def _restrict(connection) -> None:
    connection.execute(text(f'SET ROLE "{get_settings().postgres_app_user}"'))


@pytest.fixture(scope="session")
def admin_engine():
    engine = create_engine(get_settings().admin_database_url)
    yield engine
    engine.dispose()


@pytest.fixture
def db(admin_engine):
    """A session inside a transaction that is rolled back after the test.

    It holds only the application account's permissions. Tests that need a real login for that
    account are in test_database_security.py.
    """
    with admin_engine.connect() as connection:
        transaction = connection.begin()
        _restrict(connection)
        with Session(connection, join_transaction_mode="create_savepoint") as session:
            seed_demo(session)
            session.commit()
            yield session
        transaction.rollback()


@pytest.fixture
def app(db):
    application = create_app()
    application.dependency_overrides[get_session] = lambda: db
    return application


@pytest.fixture
def client(app):
    with TestClient(app, headers=APP_HEADERS) as test_client:
        yield test_client


@pytest.fixture
def sign_in(client):
    def sign_in_as(username: str, password: str | None = None):
        password = password or ("Admin@123" if username == "admin" else "Branch@123")
        return client.post("/api/v1/auth/login", json={"username": username, "password": password})

    return sign_in_as
