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


def result(client, request, outcome="PRINTED", sheets=18, remarks=None):
    return post(
        client,
        request,
        "record-print-result",
        version=request.version,
        outcome=outcome,
        sheets_printed=sheets,
        print_location="Print room 1",
        stationery_batch_ref="BATCH-1",
        remarks=remarks,
    )


def check(client, request, outcome="PASS", checklist=ALL, comments=None):
    return post(
        client,
        request,
        "verify-print",
        version=request.version,
        outcome=outcome,
        checklist=checklist,
        comments=comments,
    )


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


def test_output_has_the_full_account_and_is_released_once(client, ready, db):
    request = ready()
    assert release(client, request).status_code == 409  # before Print Once
    print_once(client, request)

    first = release(client, request)

    assert first.headers["cache-control"] == "no-store"
    body = first.json()
    assert body["test_only"] is True
    assert [len(book) for book in body["books"]] == [9, 9]
    leaf = body["books"][1][0]["leaves"][0]
    assert (leaf["cheque_number"], leaf["account_number"]) == ("126", ACCOUNT)
    assert release(client, request).status_code == 409
    assert events(db, "PRINT_OUTPUT_RELEASED") == 1
    audited = db.scalars(select(AuditEvent)).all()
    assert all(ACCOUNT not in f"{e.before_json}{e.after_json}{e.reason}" for e in audited)


def test_printed_then_passed(client, ready, db):
    request = ready()
    print_once(client, request)
    assert result(client, request).status_code == 409  # output not released yet
    release(client, request)
    assert result(client, request, sheets=17).status_code == 422

    assert result(client, request).json()["status"] == "PRINTED_PENDING_VERIFICATION"
    assert statuses(db) == ({"PRINTED"}, {"PRINTED"})
    partial = ALL | {"quality": False}
    assert check(client, request, checklist=partial).status_code == 422
    body = check(client, request).json()

    assert body["status"] == "PRINT_VERIFIED_APPROVED"
    assert body["print_locked"] is True
    assert body["verification"]["verified_by"] == "Head Office Admin"
    assert statuses(db) == ({"VERIFIED"}, {"VERIFIED"})
    assert check(client, request, "FAIL", {}, "again").status_code == 409
    assert print_once(client, request).status_code == 409


@pytest.mark.parametrize("outcome", ["FAILED", "UNCERTAIN"])
def test_a_failed_or_uncertain_print_quarantines_the_range(client, ready, db, outcome):
    request = ready()
    print_once(client, request)
    assert result(client, request, outcome, 0).status_code == 422  # needs remarks

    body = result(client, request, outcome, 0, "Printer jammed").json()

    assert body["status"] == "PRINT_EXCEPTION"
    assert statuses(db) == ({"VOID"}, {"EXCEPTION"})
    assert counters(db)["SB"] == 151  # the numbers are not given back
    assert release(client, request).status_code == 409
    assert print_once(client, request).status_code == 409


def test_a_failed_verification_quarantines_the_range(client, ready, db):
    request = ready()
    print_once(client, request)
    release(client, request)
    result(client, request)
    assert check(client, request, "FAIL", {}).status_code == 422  # needs a reason

    body = check(client, request, "FAIL", {}, "Wrong alignment").json()

    assert body["status"] == "PRINT_EXCEPTION"
    assert statuses(db) == ({"VOID"}, {"EXCEPTION"})


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE print_jobs SET print_locked = false",
        "UPDATE print_jobs SET print_attempt_count = 2",
        "UPDATE print_jobs SET output_released_at = NULL",
        "UPDATE print_jobs SET outcome = 'PRINTED'",
        "DELETE FROM print_jobs",
        "UPDATE serial_assignment_ledger SET allocation_status = 'ALLOCATED'",
        "UPDATE cheque_print_templates SET scaling_profile = 'changed'",
    ],
)
def test_the_database_keeps_the_lock_and_quarantine(client, ready, db, statement):
    request = ready()
    print_once(client, request)
    release(client, request)
    result(client, request, "FAILED", 0, "Spoiled")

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
    for action in ("consume-print-authorization", "print-output", "verify-print"):
        assert post(client, request, action, version=1).status_code in (403, 422)
    assert release(client, request).status_code == 403
    # The branch sees the status, never the serial or print details.
    own = client.get(f"/api/v1/branch/requests/{request.id}").json()
    assert own["status"] == "PRINT_ATTEMPT_CONSUMED"
    assert db.scalar(select(func.count()).select_from(SerialSequenceControl)) == 2


def test_there_is_no_reprint_retry_or_unlock_route(app):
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
        "record-print-result",
        "verify-print",
    }
    assert not [p for p in paths if any(w in p for w in ("reprint", "retry", "unlock", "reset"))]
