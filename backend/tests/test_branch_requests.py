import re

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError

from app.infrastructure import account_crypto
from app.infrastructure.models import AuditEvent, ChequeBookRequest, RequestHistory
from tests.conftest import elevated

URL = "/api/v1/branch/requests"
ACCOUNT = "1112345678901"


def payload(**changes) -> dict:
    return {
        "customer_name": "Ramesh Kumar",
        "account_number": ACCOUNT,
        "account_type": "SB",
        "book_count": 1,
        "leaves_per_book": 25,
        "cbs_verified": True,
    } | changes


@pytest.fixture
def branch1(client, sign_in):
    sign_in("branch1")
    return client


def record(db, request_id: int) -> ChequeBookRequest:
    return db.get(ChequeBookRequest, request_id)


def set_status(db, request_id: int, status: str) -> None:
    """Stands in for the Admin actions that arrive in later phases."""
    record(db, request_id).status = status
    db.commit()


def test_submit(branch1, db):
    response = branch1.post(URL, json=payload(remarks="  ", authorization_reference="SLIP-9"))

    assert response.status_code == 201
    body = response.json()
    assert re.fullmatch(r"CBR-\d{4}-\d{6}", body["request_no"])
    assert body["status"] == "SUBMITTED"
    assert body["masked_account_no"] == "••••••8901"
    assert body["remarks"] is None
    assert body["possible_duplicate"] is False
    assert [h["to_status"] for h in body["history"]] == ["SUBMITTED"]
    saved = record(db, body["id"])
    assert saved.authorization_verified and saved.cbs_checked_at


def test_request_numbers_are_unique(branch1):
    first = branch1.post(URL, json=payload()).json()
    second = branch1.post(URL, json=payload()).json()

    assert first["request_no"] != second["request_no"]


def test_account_number_is_encrypted_and_never_returned(branch1, db):
    body = branch1.post(URL, json=payload()).json()
    saved = record(db, body["id"])

    assert ACCOUNT.encode() not in saved.encrypted_account_no
    assert account_crypto.decrypt(saved.encrypted_account_no) == ACCOUNT
    for url in (URL, f"{URL}/{body['id']}", "/api/v1/branch/dashboard"):
        assert ACCOUNT not in branch1.get(url).text
    logged = db.execute(text("SELECT string_agg(a::text, '') FROM audit_events a")).scalar()
    assert ACCOUNT not in logged


@pytest.mark.parametrize(
    "changes",
    [
        {"customer_name": "   "},
        {"customer_name": "line\nbreak"},
        {"account_number": "12345"},
        {"account_number": "12345678AB"},
        {"account_type": "FD"},
        {"book_count": 0},
        {"book_count": 21},
        {"book_count": "1"},
        {"leaves_per_book": 30},
        {"cbs_verified": False},
        {"cbs_verified": None},
        {"branch_id": 2},
        {"status": "APPROVED"},
        {"remarks": "x" * 501},
    ],
)
def test_invalid_submissions_are_refused(branch1, db, changes):
    response = branch1.post(URL, json=payload(**changes))

    assert response.status_code == 422
    assert db.scalar(select(ChequeBookRequest)) is None


def test_attestation_cannot_be_omitted(branch1):
    body = payload()
    del body["cbs_verified"]

    assert branch1.post(URL, json=body).status_code == 422


def test_inactive_product_is_refused(branch1, db):
    with elevated(db):
        db.execute(text("UPDATE cheque_book_products SET active = false WHERE product_code = 'OD'"))
    db.commit()

    assert branch1.post(URL, json=payload(account_type="OD")).status_code == 422
    assert "OD" not in [p["code"] for p in branch1.get("/api/v1/branch/products").json()]


def test_products(branch1):
    products = branch1.get("/api/v1/branch/products").json()

    assert [p["code"] for p in products] == ["SB", "CA", "CC", "OD"]
    assert all(p["leaves"] == [20, 25, 50, 100] for p in products)


def test_duplicate_open_request_warns_but_is_accepted(branch1, db):
    first = branch1.post(URL, json=payload()).json()

    second = branch1.post(URL, json=payload())

    assert second.status_code == 201
    assert second.json()["possible_duplicate"] is True
    assert branch1.post(URL, json=payload(account_type="CA")).json()["possible_duplicate"] is False
    set_status(db, first["id"], "REJECTED")
    assert branch1.get(f"{URL}/{second.json()['id']}").json()["possible_duplicate"] is False


def test_other_branch_sees_nothing(client, sign_in, db):
    sign_in("branch1")
    mine = client.post(URL, json=payload()).json()
    set_status(db, mine["id"], "RETURNED")
    sign_in("branch2")

    assert client.get(URL).json() == []
    assert client.get("/api/v1/branch/dashboard").json()["counts"]["total"] == 0
    assert client.get(f"{URL}/{mine['id']}").status_code == 404
    assert client.get(f"{URL}/999999").status_code == 404
    change = payload(version=1, customer_name="Changed")
    assert client.post(f"{URL}/{mine['id']}/resubmit", json=change).status_code == 404
    assert record(db, mine["id"]).customer_name == "Ramesh Kumar"
    denied = db.scalars(select(AuditEvent).where(AuditEvent.event_type == "ACCESS_DENIED")).all()
    assert {d.entity_id for d in denied} == {mine["request_no"]}
    # The same account at another branch is not disclosed to this one.
    assert client.post(URL, json=payload()).json()["possible_duplicate"] is False


def test_admin_cannot_use_branch_routes(client, sign_in):
    sign_in("admin")

    assert client.get(URL).status_code == 403
    assert client.post(URL, json=payload()).status_code == 403


def test_dashboard_counts(branch1, db):
    statuses = [
        "SUBMITTED",
        "PRINT_READY",
        "PRINT_VERIFIED_APPROVED",
        "DISPATCHED",
        "RECEIVED",
        "COMPLETED",
        "REJECTED",
    ]
    for status in statuses:
        set_status(db, branch1.post(URL, json=payload()).json()["id"], status)

    body = branch1.get("/api/v1/branch/dashboard").json()

    assert body["counts"] == {
        "total": 7,
        "submitted": 2,
        "printed": 1,
        "dispatched": 1,
        "received": 2,
    }
    assert len(body["recent"]) == 6


def test_resubmit_returned_request(branch1, db):
    created = branch1.post(URL, json=payload()).json()
    set_status(db, created["id"], "RETURNED")
    change = payload(version=1, customer_name="Ramesh K Sharma", book_count=2)
    del change["account_number"]

    response = branch1.post(f"{URL}/{created['id']}/resubmit", json=change)

    assert response.status_code == 200
    body = response.json()
    assert (body["status"], body["version"], body["book_count"]) == ("RESUBMITTED", 2, 2)
    assert body["masked_account_no"] == "••••••8901"
    assert body["request_no"] == created["request_no"]
    assert [h["to_status"] for h in body["history"]] == ["SUBMITTED", "RESUBMITTED"]
    event = db.scalar(select(AuditEvent).where(AuditEvent.event_type == "REQUEST_RESUBMITTED"))
    assert event.before_json["customer_name"] == "Ramesh Kumar"


def test_resubmit_needs_returned_status_and_current_version(branch1, db):
    created = branch1.post(URL, json=payload()).json()
    url = f"{URL}/{created['id']}/resubmit"

    assert branch1.post(url, json=payload(version=1)).status_code == 409
    set_status(db, created["id"], "RETURNED")
    assert branch1.post(url, json=payload(version=7)).status_code == 409


def test_history_is_append_only(branch1, db):
    branch1.post(URL, json=payload())
    assert db.scalar(select(RequestHistory))

    with elevated(db), pytest.raises(DBAPIError, match="append-only"):
        with db.begin_nested():
            db.execute(text("DELETE FROM request_history"))
