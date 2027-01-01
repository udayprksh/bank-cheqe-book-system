from types import SimpleNamespace

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError

from app.application import print_jobs
from app.domain.printing import VERIFICATION_CHECKLIST
from app.infrastructure.models import (
    AuditEvent,
    ChequeBook,
    PrintJob,
    SerialAssignment,
    SerialSequenceControl,
)
from tests.test_serials import counters, print_ready

ADMIN = "/api/v1/admin/requests"
JOBS = "/api/v1/admin/print-jobs"
ACCOUNT = "1112345678901"
ALL = {key: True for key in VERIFICATION_CHECKLIST}


@pytest.fixture
def ready(db, client, sign_in):
    """A print-ready request of two books, with the Admin signed in."""

    def make(**kwargs):
        request = print_ready(db, books=2, **kwargs)
        sign_in("admin")
        return request

    return make


def post(client, request, action, **body):
    return client.post(f"{ADMIN}/{request.id}/{action}", json=body)


def print_once(client, request):
    return post(
        client, request, "consume-print-authorization", version=request.version, confirmed=True
    )


def release(client, request):
    return post(client, request, "print-output", version=request.version)


def check(client, request, checklist=ALL, comments=None):
    return post(
        client,
        request,
        "verify-print",
        version=request.version,
        checklist=checklist,
        comments=comments,
    )


def cancel(client, request, reason="Wrong customer name"):
    return post(client, request, "cancel-print", version=request.version, reason=reason)


def statuses(db) -> tuple[set[str], set[str]]:
    db.expire_all()
    return (
        set(db.scalars(select(SerialAssignment.allocation_status))),
        set(db.scalars(select(ChequeBook.book_status))),
    )


def events(db, event: str) -> int:
    return db.scalar(select(func.count()).where(AuditEvent.event_type == event))


def test_print_once_allocates_locks_and_snapshots(client, ready, db):
    request = ready()

    body = print_once(client, request).json()

    assert body["status"] == "PRINT_ATTEMPT_CONSUMED"
    assert body["print_locked"] is True
    assert [(b["serial_start"], b["serial_end"]) for b in body["books"]] == [(101, 125), (126, 150)]
    assert body["physical_sheet_count"] == 18
    assert body["output_released_at"] is None
    assert counters(db)["SB"] == 151
    job = db.scalar(select(PrintJob))
    assert job.print_attempt_count == 1
    assert job.branch_micr_code_snapshot == "TEST-MICR-001"
    assert len(job.print_data_manifest_hash) == 64
    assert events(db, "PRINT_AUTHORIZATION_CONSUMED") == 1
    assert ACCOUNT not in str(body)


def test_print_once_works_only_once(client, ready, db):
    request = ready()
    version = request.version
    print_once(client, request)

    for again in (version, version + 1):
        second = post(
            client, request, "consume-print-authorization", version=again, confirmed=True
        )
        assert second.status_code == 409
        assert "already used" in second.json()["error"]["message"]

    assert counters(db)["SB"] == 151
    assert db.scalar(select(func.count()).select_from(PrintJob)) == 1


def test_print_once_needs_confirmation_and_a_current_version(client, ready, db):
    request = ready()

    unconfirmed = post(client, request, "consume-print-authorization", version=request.version)
    stale = post(client, request, "consume-print-authorization", version=1, confirmed=True)

    assert (unconfirmed.status_code, stale.status_code) == (422, 409)
    assert counters(db)["SB"] == 101


def test_a_paused_sequence_consumes_nothing(client, ready, db):
    request = ready()
    client.post("/api/v1/admin/serial-sequences/SB/pause", json={"version": 1, "reason": "x"})

    assert print_once(client, request).status_code == 409

    db.expire_all()
    assert request.status == "PRINT_READY"
    assert db.scalar(select(func.count()).select_from(PrintJob)) == 0


def test_production_refuses_before_consuming_anything(client, ready, db, monkeypatch):
    request = ready()
    monkeypatch.setattr(
        print_jobs, "get_settings", lambda: SimpleNamespace(app_env="production")
    )

    response = print_once(client, request)

    assert response.status_code == 409
    assert response.json()["error"]["message"] == "Production printing is disabled"
    assert counters(db)["SB"] == 101


def test_a_failure_part_way_rolls_everything_back(client, ready, db, monkeypatch):
    request = ready()

    def fail(*args, **kwargs):
        raise RuntimeError("stopped before commit")

    monkeypatch.setattr(print_jobs, "transition", fail)
    assert print_once(client, request).status_code == 500

    assert counters(db)["SB"] == 101
    assert db.scalar(select(func.count()).select_from(PrintJob)) == 0
    assert db.scalar(select(func.count()).select_from(SerialAssignment)) == 0


def test_reprinting_keeps_the_serials_and_counts_each_print(client, ready, db):
    request = ready()
    assert release(client, request).status_code == 409  # no serials yet
    print_once(client, request)

    first = release(client, request)
    first_time = client.get(f"{JOBS}/{request.id}").json()["output_released_at"]
    second = release(client, request)

    assert first.headers["cache-control"] == "no-store"
    assert second.json() == first.json()
    body = first.json()
    assert body["test_only"] is True
    assert [len(book) for book in body["books"]] == [9, 9]
    leaf = body["books"][1][0]["leaves"][0]
    assert (leaf["cheque_number"], leaf["account_number"]) == ("126", ACCOUNT)
    job = client.get(f"{JOBS}/{request.id}").json()
    assert (job["print_count"], job["output_released_at"]) == (2, first_time)
    assert counters(db)["SB"] == 151
    assert statuses(db) == ({"ALLOCATED"}, {"AUTHORIZED"})
    assert events(db, "PRINT_OUTPUT_RELEASED") == 2
    audited = db.scalars(select(AuditEvent)).all()
    assert all(ACCOUNT not in f"{e.before_json}{e.after_json}{e.reason}" for e in audited)


def test_pass_locks_the_serials_and_ends_printing(client, ready, db):
    request = ready()
    print_once(client, request)
    assert check(client, request).status_code == 409  # nothing printed yet
    release(client, request)
    assert check(client, request, ALL | {"quality": False}).status_code == 422

    body = check(client, request).json()

    assert body["status"] == "PRINT_VERIFIED_APPROVED"
    assert body["outcome"] == "PRINTED"
    assert body["verification"]["verified_by"] == "Head Office Admin"
    assert statuses(db) == ({"VERIFIED"}, {"VERIFIED"})
    for refused in (release, check, cancel, print_once):
        assert refused(client, request).status_code == 409


@pytest.mark.parametrize("printed", [False, True])
def test_cancel_blocks_the_numbers_for_good(client, ready, db, printed):
    request = ready()
    print_once(client, request)
    if printed:
        release(client, request)
    assert cancel(client, request, "  ").status_code == 422  # needs a reason

    body = cancel(client, request).json()

    assert body["status"] == "PRINT_EXCEPTION"
    assert body["cancel_reason"] == "Wrong customer name"
    assert statuses(db) == ({"VOID"}, {"EXCEPTION"})
    assert counters(db)["SB"] == 151  # the numbers are not given back
    for refused in (release, check, cancel, print_once):
        assert refused(client, request).status_code == 409
    assert events(db, "PRINT_EXCEPTION") == 1


@pytest.mark.parametrize(
    "ending, status",
    [(check, "PRINT_VERIFIED_APPROVED"), (cancel, "PRINT_EXCEPTION")],
)
def test_a_job_recorded_as_printed_before_the_change_can_still_end(
    client, ready, db, ending, status
):
    request = ready()
    print_once(client, request)
    release(client, request)
    # The state the removed outcome form left behind.
    db.execute(text("UPDATE print_jobs SET outcome = 'PRINTED'"))
    db.execute(text("UPDATE serial_assignment_ledger SET allocation_status = 'PRINTED'"))
    db.execute(text("UPDATE cheque_books SET book_status = 'PRINTED'"))
    db.execute(text("UPDATE cheque_book_requests SET status = 'PRINTED_PENDING_VERIFICATION'"))
    db.commit()

    assert release(client, request).status_code == 409
    assert ending(client, request).json()["status"] == status


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE print_jobs SET print_locked = false",
        "UPDATE print_jobs SET print_attempt_count = 5",
        "UPDATE print_jobs SET output_released_at = NULL",
        "UPDATE print_jobs SET outcome = 'PRINTED'",
        "DELETE FROM print_jobs",
        "UPDATE serial_assignment_ledger SET allocation_status = 'ALLOCATED'",
        "UPDATE cheque_print_templates SET scaling_profile = 'changed'",
    ],
)
def test_the_database_keeps_a_closed_job_closed(client, ready, db, statement):
    request = ready()
    print_once(client, request)
    release(client, request)
    cancel(client, request)

    with pytest.raises(DBAPIError):
        with db.begin_nested():
            db.execute(text(statement))


def test_the_database_never_lowers_the_print_count(client, ready, db):
    request = ready()
    print_once(client, request)
    release(client, request)
    release(client, request)

    for statement in (
        "UPDATE print_jobs SET print_attempt_count = 1",
        "UPDATE print_jobs SET output_released_at = now() + interval '1 day'",
    ):
        with pytest.raises(DBAPIError):
            with db.begin_nested():
                db.execute(text(statement))


def test_jobs_are_listed_and_branch_users_are_refused(client, ready, db, sign_in):
    request = ready()
    assert client.get(f"{JOBS}/{request.id}").status_code == 404
    print_once(client, request)
    assert [j["request_no"] for j in client.get(JOBS).json()] == [request.request_no]
    assert client.get(f"{JOBS}/checklist").json() == VERIFICATION_CHECKLIST

    sign_in("branch1")
    assert client.get(JOBS).status_code == 403
    for action in (
        "consume-print-authorization",
        "print-output",
        "verify-print",
        "cancel-print",
    ):
        assert post(client, request, action, version=1).status_code in (403, 422)
    assert release(client, request).status_code == 403
    # The branch sees the status, never the serial or print details.
    own = client.get(f"/api/v1/branch/requests/{request.id}").json()
    assert own["status"] == "PRINT_ATTEMPT_CONSUMED"
    assert db.scalar(select(func.count()).select_from(SerialSequenceControl)) == 2


def test_there_is_no_release_unlock_or_reset_route(app):
    paths = app.openapi()["paths"]
    actions = {
        path.removeprefix(ADMIN + "/{request_id}/")
        for path, methods in paths.items()
        if "post" in methods and path.startswith(ADMIN + "/{request_id}/")
    }

    assert actions == {
        "start-review",
        "approve",
        "return",
        "reject",
        "consume-print-authorization",
        "print-output",
        "verify-print",
        "cancel-print",
    }
    assert not [p for p in paths if any(w in p for w in ("release", "retry", "unlock", "reset"))]
