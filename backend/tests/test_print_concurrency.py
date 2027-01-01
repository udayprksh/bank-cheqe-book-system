"""Double clicks on Print Once and on output release, on real separate connections."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.application import print_jobs
from app.application.requests import RequestConflict
from app.infrastructure.database import get_engine
from app.infrastructure.models import PrintJob
from tests.test_serial_concurrency import committed  # noqa: F401  (fixture)
from tests.test_serials import ORIGIN, counters, print_ready, user

REFUSED = (print_jobs.PrintRefused, RequestConflict)


def at_once(action, times: int = 4) -> list[bool]:
    start = Barrier(times)

    def run(_) -> bool:
        with Session(get_engine()) as session:
            admin = user(session, "admin")
            start.wait()
            try:
                action(session, admin)
            except REFUSED:
                return False
            return True

    with ThreadPoolExecutor(times) as pool:
        return sorted(pool.map(run, range(times)))


def test_only_one_of_several_clicks_prints_and_releases(committed):  # noqa: F811
    request = print_ready(committed, books=2)
    request_id, version = request.id, request.version
    committed.commit()

    consumed = at_once(
        lambda s, u: print_jobs.consume_authorization(s, u, request_id, version, ORIGIN)
    )
    released = at_once(
        lambda s, u: print_jobs.release_output(s, u, request_id, version + 1, ORIGIN)
    )

    assert consumed == released == [False, False, False, True]
    assert counters(committed)["SB"] == 151
    assert committed.scalar(select(func.count()).select_from(PrintJob)) == 1
