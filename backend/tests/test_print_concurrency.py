"""Simultaneous clicks on Print Once, output release and dispatch, on real separate connections."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.application import dispatches, print_jobs
from app.application.requests import RequestConflict
from app.domain.printing import VERIFICATION_CHECKLIST
from app.infrastructure.database import get_engine
from app.infrastructure.models import DispatchItem, PrintJob
from tests.test_serial_concurrency import committed  # noqa: F401  (fixture)
from tests.test_serials import ORIGIN, counters, print_ready, user

REFUSED = (print_jobs.PrintRefused, RequestConflict, dispatches.DispatchRefused)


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

    assert consumed == [False, False, False, True]
    assert released == [True] * 4
    committed.expire_all()
    # Four prints at once are each counted.
    assert committed.scalar(select(PrintJob.print_attempt_count)) == 4
    assert counters(committed)["SB"] == 151
    assert committed.scalar(select(func.count()).select_from(PrintJob)) == 1


def test_two_admins_cannot_dispatch_the_same_books(committed):  # noqa: F811
    request = print_ready(committed)
    request_id, version = request.id, request.version
    everything = {key: True for key in VERIFICATION_CHECKLIST}
    for step, args in (
        (print_jobs.consume_authorization, (version,)),
        (print_jobs.release_output, (version + 1,)),
        (print_jobs.pass_print, (version + 1, everything, None)),
    ):
        # A freshly loaded Admin for each step, as each web request has.
        step(committed, user(committed, "admin"), request_id, *args, ORIGIN)
    committed.commit()

    created = at_once(lambda s, u: dispatches.create(s, u, [request_id], ORIGIN))

    assert created == [False, False, False, True]
    assert committed.scalar(select(func.count()).select_from(DispatchItem)) == 1
