import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.config import Settings

# Tests use their own database. Set before the application reads its settings.
os.environ["POSTGRES_DB"] = f"{Settings().postgres_db.removesuffix('_test')}_test"
os.environ["APP_ENV"] = "development"

from app.infrastructure.database import get_engine, get_session  # noqa: E402
from app.main import create_app  # noqa: E402
from app.seed import seed_demo  # noqa: E402

ALEMBIC_INI = Path(__file__).resolve().parents[1] / "alembic.ini"
APP_HEADERS = {"X-Requested-With": "cheque-app"}


@pytest.fixture(scope="session", autouse=True)
def migrated_database():
    # Start empty: end-to-end runs also use this database and leave rows behind.
    command.downgrade(Config(ALEMBIC_INI), "base")
    command.upgrade(Config(ALEMBIC_INI), "head")


@pytest.fixture
def db():
    """A session inside a transaction that is rolled back after the test."""
    with get_engine().connect() as connection:
        transaction = connection.begin()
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
