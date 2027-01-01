import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError

from app.domain.printing import VERIFICATION_CHECKLIST
from app.infrastructure.models import (
    AuditEvent,
    ChequeBook,
    ChequeBookRequest,
    DispatchItem,
    SerialAssignment,
)
from tests.test_print_jobs import ACCOUNT, check, print_once, release, result
from tests.test_serials import counters, print_ready

ADMIN = "/api/v1/admin/dispatches"
BRANCH = "/api/v1/branch/dispatches"


@pytest.fixture
def printed(db, client, sign_in):
    """A request taken through Print Once and the recorded print; verified unless told not to."""

    def make(books=1, branch="branch1", verify=True):
        request = print_ready(db, books=books, branch=branch)
        sign_in("admin")
        print_once(client, request)
        release(client, request)
        result(client, request, sheets=books * 9)
        if verify:
            check(client, request)
        db.refresh(request)
        return request

    return make


def create(client, *items):
    return client.post(ADMIN, json={"request_ids": [r.id for r in items]})


def send(client, dispatch):
    return client.post(
        f"{ADMIN}/{dispatch['id']}/mark-dispatched",
        json={"version": dispatch["version"], "confirmed": True},
    )


def receive(client, dispatch, remarks=None, version=None):
    return client.post(
        f"{BRANCH}/{dispatch['id']}/confirm-receipt",
        json={"version": version or dispatch["version"], "confirmed": True, "remarks": remarks},
    )


def report(client, dispatch, note="One book is missing"):
    return client.post(
        f"{BRANCH}/{dispatch['id']}/report-discrepancy",
        json={"version": dispatch["version"], "note": note},
    )


def state(db) -> tuple[set[str], set[str], set[str]]:
    db.expire_all()
    return (
        set(db.scalars(select(ChequeBookRequest.status))),
        set(db.scalars(select(ChequeBook.book_status))),
        set(db.scalars(select(SerialAssignment.allocation_status))),
    )


def events(db, event: str) -> int:
    return db.scalar(select(func.count()).where(AuditEvent.event_type == event))


def test_slip_serials_come_from_the_ledger(client, printed, db):
    first, second = printed(books=2), printed()
    assert len(client.get(f"{ADMIN}/available").json()) == 3

    body = create(client, first, second).json()

    ledger = db.scalars(select(SerialAssignment).order_by(SerialAssignment.serial_start)).all()
    ranges = [(i["serial_start"], i["serial_end"]) for i in body["items"]]
    assert ranges == [(r.serial_start, r.serial_end) for r in ledger]
    assert (body["total_books"], body["total_leaves"]) == (3, 75)
    assert body["status"] == "PREPARED"
    assert body["dispatch_no"].startswith("DSP-") and body["slip_no"].startswith("DS-")
    assert body["branch_code"] == "BR001"
    assert ACCOUNT not in str(body)
    assert client.get(f"{ADMIN}/available").json() == []
    assert client.get(f"{ADMIN}/{body['id']}/dispatch-slip").json() == body
    assert events(db, "DISPATCH_PREPARED") == 1
    # Preparing a dispatch does not move the request yet.
    assert state(db)[0] == {"PRINT_VERIFIED_APPROVED"}


def test_serials_cannot_be_typed(client, printed):
    request = printed()
    response = client.post(ADMIN, json={"request_ids": [request.id], "serial_start": 1})
    assert response.status_code == 422


def test_unverified_books_are_refused(client, printed, db):
    unverified = printed(verify=False)

    assert client.get(f"{ADMIN}/available").json() == []
    response = create(client, unverified)

    assert response.status_code == 409
    assert "has not passed print verification" in response.json()["error"]["message"]
    assert db.scalar(select(func.count()).select_from(DispatchItem)) == 0


def test_already_dispatched_books_are_refused(client, printed, db):
    request = printed()
    create(client, request)

    again = create(client, request)

    assert again.status_code == 409
    assert "already in a dispatch" in again.json()["error"]["message"]
    assert db.scalar(select(func.count()).select_from(DispatchItem)) == 1


def test_one_dispatch_is_for_one_branch(client, printed, db):
    main, market = printed(), printed(branch="branch2")

    response = create(client, main, market)

    assert response.status_code == 409
    assert "same branch" in response.json()["error"]["message"]
    assert db.scalar(select(func.count()).select_from(DispatchItem)) == 0


def test_details_change_only_before_handover(client, printed):
    dispatch = create(client, printed()).json()
    details = {
        "version": dispatch["version"],
        "mode": "BANK_MESSENGER",
        "courier_name": "  Sample Messenger ",
        "tracking_no": "",
        "dispatch_date": "2027-01-02",
        "remarks": None,
    }

    saved = client.put(f"{ADMIN}/{dispatch['id']}", json=details).json()
    assert (saved["courier_name"], saved["tracking_no"]) == ("Sample Messenger", None)
    assert client.put(f"{ADMIN}/{dispatch['id']}", json=details).status_code == 409  # stale

    sent = send(client, saved).json()
    late = client.put(f"{ADMIN}/{dispatch['id']}", json=details | {"version": sent["version"]})
    assert late.status_code == 409
    assert send(client, sent).status_code == 409


def test_request_to_receipt(client, printed, sign_in, db):
    request = printed(books=2)
    serials_before = counters(db)
    dispatch = create(client, request).json()

    sign_in("branch1")
    assert client.get(BRANCH).json() == []  # not visible until it has left
    assert receive(client, dispatch).status_code == 404

    sign_in("admin")
    sent = send(client, dispatch).json()
    assert state(db) == ({"DISPATCHED"}, {"DISPATCHED"}, {"DISPATCHED"})

    sign_in("branch1")
    assert [d["dispatch_no"] for d in client.get(BRANCH).json()] == [sent["dispatch_no"]]
    unticked = client.post(
        f"{BRANCH}/{sent['id']}/confirm-receipt", json={"version": sent["version"]}
    )
    assert unticked.status_code == 422
    received = receive(client, sent).json()

    assert (received["status"], received["received_by"]) == ("RECEIVED", "Branch User")
    assert state(db) == ({"RECEIVED"}, {"RECEIVED"}, {"RECEIVED"})
    assert all(b.received_at for b in db.scalars(select(ChequeBook)))
    assert receive(client, received).status_code == 409
    assert counters(db) == serials_before
    assert (events(db, "DISPATCHED"), events(db, "RECEIPT_CONFIRMED")) == (1, 1)
    timeline = client.get(f"/api/v1/branch/requests/{request.id}").json()["history"]
    assert [h["to_status"] for h in timeline][-2:] == ["DISPATCHED", "RECEIVED"]


def test_only_the_destination_branch_can_confirm(client, printed, sign_in, db):
    dispatch = send(client, create(client, printed()).json()).json()

    assert receive(client, dispatch).status_code == 403  # Head Office cannot confirm
    sign_in("branch2")
    assert client.get(BRANCH).json() == []
    assert receive(client, dispatch).status_code == 404
    assert report(client, dispatch).status_code == 404

    assert state(db)[0] == {"DISPATCHED"}
    assert events(db, "ACCESS_DENIED") == 3
    assert client.get(ADMIN).status_code == 403


def test_a_discrepancy_holds_the_dispatch(client, printed, sign_in, db):
    dispatch = send(client, create(client, printed()).json()).json()
    sign_in("branch1")
    assert report(client, dispatch, note="   ").status_code == 422

    held = report(client, dispatch).json()

    assert (held["status"], held["discrepancy_note"]) == ("DISPATCHED", "One book is missing")
    assert state(db)[0] == {"DISPATCHED"}
    assert report(client, held).status_code == 409
    assert receive(client, held).status_code == 409  # needs remarks
    done = receive(client, held, remarks="Found in the second parcel").json()
    assert done["status"] == "RECEIVED"
    assert done["discrepancy_note"] == "One book is missing"
    assert events(db, "DISPATCH_DISCREPANCY_REPORTED") == 1


def test_slip_copies_are_numbered_and_logged(client, printed, db):
    request = printed()
    dispatch = create(client, request).json()
    url = f"{ADMIN}/{dispatch['id']}/dispatch-slip/print-record"
    before = (counters(db), state(db))

    first, second = client.post(url).json(), client.post(url).json()

    assert (first["copy_number"], first["duplicate"]) == (1, False)
    assert (second["copy_number"], second["duplicate"]) == (2, True)
    assert events(db, "DISPATCH_SLIP_PRINTED") == 2
    assert (counters(db), state(db)) == before


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE dispatch_items SET serial_start_snapshot = 1",
        "DELETE FROM dispatch_items",
        "DELETE FROM dispatch_slips",
        "DELETE FROM dispatches",
        "UPDATE dispatches SET branch_id = branch_id + 1",
        "UPDATE dispatches SET tracking_no = 'X'",
        "UPDATE dispatches SET status = 'PREPARED'",
    ],
)
def test_the_database_protects_a_dispatch(client, printed, db, statement):
    dispatch = send(client, create(client, printed()).json()).json()
    client.post(f"{ADMIN}/{dispatch['id']}/dispatch-slip/print-record")

    with pytest.raises(DBAPIError):
        db.execute(text(statement))
