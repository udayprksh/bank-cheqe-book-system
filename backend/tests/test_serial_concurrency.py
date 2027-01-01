"""Many allocations at the same moment, on real separate database connections."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.application import serials
from app.infrastructure.database import get_engine
from app.infrastructure.models import SerialAssignment
from app.seed import seed_demo
from tests.conftest import ALEMBIC_INI
from tests.test_serials import ORIGIN, counters, print_ready, user


@pytest.fixture
def committed():
    """Committed data, so that every thread can see it."""
    try:
        with Session(get_engine()) as session:
            seed_demo(session)
            session.commit()
            yield session
    finally:
        # Append-only tables cannot be emptied, so rebuild the test database.
        command.downgrade(Config(ALEMBIC_INI), "base")
        command.upgrade(Config(ALEMBIC_INI), "head")


def together(request_ids: list[int]) -> list[bool]:
    """Allocate every id at once. True for each one that succeeded."""
    start = Barrier(len(request_ids))

    def run(request_id: int) -> bool:
        with Session(get_engine()) as session:
            admin = user(session, "admin")
            start.wait()
            try:
                serials.allocate(session, admin, request_id, ORIGIN)
            except serials.AllocationRefused:
                return False
            session.commit()
            return True

    with ThreadPoolExecutor(len(request_ids)) as pool:
        return list(pool.map(run, request_ids))


def test_simultaneous_allocations_never_overlap_or_leave_gaps(committed):
    mix = [("SB", 2, 25), ("CA", 1, 20), ("CC", 3, 50), ("OD", 1, 100)] * 3
    ids = [print_ready(committed, t, books, leaves).id for t, books, leaves in mix]
    committed.commit()

    assert all(together(ids))

    rows = committed.scalars(select(SerialAssignment)).all()
    assert len(rows) == sum(books for _, books, _ in mix)
    expected = {"SB": 101 + 3 * 50, "CA_FAMILY": 101 + 3 * (20 + 150 + 100)}
    assert counters(committed) == expected
    for group, next_serial in expected.items():
        serial_numbers = sorted(
            n
            for row in rows
            if row.sequence_group == group
            for n in range(row.serial_start, row.serial_end + 1)
        )
        assert serial_numbers == list(range(101, next_serial))


def test_the_same_request_cannot_be_allocated_twice_at_once(committed):
    request_id = print_ready(committed, books=2).id
    committed.commit()

    assert sorted(together([request_id] * 4)) == [False, False, False, True]
    assert counters(committed)["SB"] == 151
