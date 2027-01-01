"""Two Admins deciding at the same moment, on real separate database connections."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from alembic import command
from alembic.config import Config
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.application import audit, requests, review
from app.domain.requests import RequestStatus
from app.infrastructure.database import get_engine
from app.infrastructure.models import RequestHistory, User
from app.seed import seed_demo
from tests.conftest import ALEMBIC_INI


def test_only_one_of_two_simultaneous_decisions_wins():
    engine = get_engine()
    origin = audit.Origin()
    try:
        # Committed data, so that both threads can see it.
        with Session(engine) as session:
            seed_demo(session)
            session.commit()
            branch = session.scalar(select(User).where(User.username == "branch1"))
            admin_id = session.scalar(select(User.id).where(User.username == "admin"))
            details = requests.RequestDetails("Race Test", "SB", 1, 25, None, None)
            request = requests.submit(session, branch, details, "1112345678901", origin)
            request_id = request.id
            version = review.start_review(
                session, session.get(User, admin_id), request_id, origin
            ).version

        start = Barrier(2)

        def decide(decision: RequestStatus) -> bool:
            with Session(engine) as session:
                user = session.get(User, admin_id)
                start.wait()
                try:
                    review.decide(session, user, request_id, version, decision, "race", origin)
                except requests.RequestConflict:
                    return False
                return True

        with ThreadPoolExecutor(2) as pool:
            won = list(pool.map(decide, [RequestStatus.APPROVED, RequestStatus.REJECTED]))

        assert sorted(won) == [False, True]
        with Session(engine) as session:
            decisions = session.scalar(
                select(func.count()).where(
                    RequestHistory.to_status.in_(["APPROVED", "REJECTED"])
                )
            )
        assert decisions == 1
    finally:
        # Append-only tables cannot be emptied, so rebuild the test database.
        command.downgrade(Config(ALEMBIC_INI), "base")
        command.upgrade(Config(ALEMBIC_INI), "head")
