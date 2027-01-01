from alembic import command
from alembic.config import Config
from sqlalchemy import text

from app.infrastructure.database import get_engine
from tests.conftest import ALEMBIC_INI


def current_revision() -> str | None:
    with get_engine().connect() as connection:
        return connection.execute(text("SELECT version_num FROM alembic_version")).scalar()


def test_upgrade_downgrade_upgrade():
    config = Config(ALEMBIC_INI)

    command.upgrade(config, "head")
    assert current_revision() == "0014"

    command.downgrade(config, "base")
    assert current_revision() is None

    command.upgrade(config, "head")
    assert current_revision() == "0014"


def test_models_match_the_migrations():
    command.check(Config(ALEMBIC_INI))


def test_reference_data():
    with get_engine().connect() as connection:
        products = connection.execute(
            text("SELECT product_code, leaves_count FROM cheque_book_products")
        ).all()
        roles = connection.execute(text("SELECT code FROM roles ORDER BY code")).scalars().all()

    assert set(products) == {(p, n) for p in ("SB", "CA", "CC", "OD") for n in (20, 25, 50, 100)}
    assert roles == ["ADMIN", "BRANCH"]
