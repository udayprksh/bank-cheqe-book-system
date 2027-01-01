from datetime import datetime, timedelta

import pytest
from sqlalchemy import func, select

from app.application.requests import BANK_TIMEZONE
from app.domain.requests import ADMIN_DASHBOARD_GROUPS
from app.infrastructure.models import (
    AuditEvent,
    ChequeBookRequest,
    SerialAssignment,
    SerialSequenceControl,
)

BRANCH = "/api/v1/branch/requests"
URL = "/api/v1/admin/requests"


def payload(**changes) -> dict:
    return {
        "customer_name": "Ramesh Kumar",
        "account_number": "1112345678901",
        "account_type": "SB",
        "book_count": 1,
        "leaves_per_book": 25,
        "cbs_verified": True,
    } | changes


@pytest.fixture
def make(client, sign_in):
    """Submit as a branch, then leave the client signed out of that branch."""

    def submit(username="branch1", **changes) -> dict:
        sign_in(username)
        return client.post(BRANCH, json=payload(**changes)).json()

    return submit


@pytest.fixture
def admin(client, sign_in):
    def sign_in_admin():
        sign_in("admin")
        return client

    return sign_in_admin


def act(client, request_id: int, action: str, **body):
    return client.post(f"{URL}/{request_id}/{action}", json=body or None)


def under_review(client, request_id: int) -> int:
    return act(client, request_id, "start-review").json()["version"]


def history(body: dict) -> list[str]:
    return [h["to_status"] for h in body["history"]]


def count_events(db, event: str) -> int:
    return db.scalar(select(func.count()).where(AuditEvent.event_type == event))


def test_admin_sees_every_branch_with_masked_account(make, admin):
    make("branch1")
    make("branch2", account_number="2223456789012")

    response = admin().get(URL)

    assert [r["branch_code"] for r in response.json()] == ["BR002", "BR001"]
    assert "2223456789012" not in response.text


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("get", "/api/v1/admin/dashboard"),
        ("get", "/api/v1/admin/branches"),
        ("get", URL),
        ("get", f"{URL}/1"),
        ("post", f"{URL}/1/start-review"),
        ("post", f"{URL}/1/approve"),
        ("post", f"{URL}/1/return"),
        ("post", f"{URL}/1/reject"),
    ],
)
def test_branch_user_is_refused_everywhere(client, sign_in, method, path):
    sign_in("branch1")
    body = {"json": {"version": 1, "reason": "x", "review_confirmed": True}}

    response = getattr(client, method)(path, **(body if method == "post" else {}))

    assert response.status_code == 403


def test_filters(make, admin, db):
    first = make("branch1")
    second = make("branch2", account_type="CA")
    client = admin()
    today = datetime.now(BANK_TIMEZONE).date()

    def ids(**params):
        return [r["id"] for r in client.get(URL, params=params).json()]

    assert ids(search=first["request_no"][-6:]) == [first["id"]]
    assert ids(search="%") == []
    assert ids(branch="BR002") == [second["id"]]
    assert ids(account_type="SB") == [first["id"]]
    assert ids(status="SUBMITTED") == [second["id"], first["id"]]
    assert ids(status="REJECTED") == []
    assert ids(submitted_from=today, submitted_to=today) == [second["id"], first["id"]]
    assert ids(submitted_to=today - timedelta(days=1)) == []
    assert ids(pending_review=True) == [first["id"], second["id"]]
    assert client.get(URL, params={"status": "DRAFT"}).status_code == 422


def test_start_review_is_safe_to_repeat(make, admin, db):
    created = make()
    client = admin()

    first = act(client, created["id"], "start-review").json()
    second = act(client, created["id"], "start-review").json()

    assert first["status"] == second["status"] == "UNDER_REVIEW"
    assert first["version"] == second["version"] == 2
    assert history(second) == ["SUBMITTED", "UNDER_REVIEW"]
    assert count_events(db, "REQUEST_REVIEW_STARTED") == 1


def test_approve_makes_print_ready_without_serials(make, admin, db):
    created = make()
    client = admin()
    version = under_review(client, created["id"])

    body = act(client, created["id"], "approve", version=version, review_confirmed=True).json()

    assert body["status"] == "PRINT_READY"
    assert history(body) == ["SUBMITTED", "UNDER_REVIEW", "APPROVED", "PRINT_READY"]
    assert count_events(db, "REQUEST_APPROVED") == 1
    # Approval assigns nothing: the ledger stays empty and neither counter moves.
    assert db.scalar(select(func.count()).select_from(SerialAssignment)) == 0
    assert set(db.scalars(select(SerialSequenceControl.next_serial))) == {101}


def test_approval_needs_confirmation_and_review(make, admin):
    created = make()
    client = admin()

    # Not yet under review.
    early = act(client, created["id"], "approve", version=1, review_confirmed=True)
    assert early.status_code == 409
    version = under_review(client, created["id"])
    assert act(client, created["id"], "approve", version=version).status_code == 422


@pytest.mark.parametrize(
    ("action", "status"), [("return", "RETURNED"), ("reject", "REJECTED")]
)
def test_return_and_reject_need_a_reason(make, admin, client, sign_in, db, action, status):
    created = make()
    admin()
    version = under_review(client, created["id"])

    for reason in (None, "   "):
        assert act(client, created["id"], action, version=version, reason=reason).status_code == 422
    body = act(client, created["id"], action, version=version, reason="Name mismatch").json()

    assert body["status"] == status
    assert body["history"][-1]["reason"] == "Name mismatch"
    event = db.scalar(select(AuditEvent).where(AuditEvent.event_type == f"REQUEST_{status}"))
    assert event.reason == "Name mismatch"
    assert (event.before_json, event.after_json) == (
        {"status": "UNDER_REVIEW"},
        {"status": status},
    )
    sign_in("branch1")
    seen = client.get(f"{BRANCH}/{created['id']}").json()
    assert seen["history"][-1]["reason"] == "Name mismatch"


def test_rejected_is_final(make, admin):
    created = make()
    client = admin()
    version = under_review(client, created["id"])
    version = act(client, created["id"], "reject", version=version, reason="No").json()["version"]

    assert act(client, created["id"], "start-review").status_code == 409
    again = act(client, created["id"], "approve", version=version, review_confirmed=True)
    assert again.status_code == 409


def test_stale_version_cannot_overwrite_a_decision(make, admin, db):
    created = make()
    client = admin()
    version = under_review(client, created["id"])
    act(client, created["id"], "return", version=version, reason="Fix name")

    late = act(client, created["id"], "approve", version=version, review_confirmed=True)

    assert late.status_code == 409
    assert db.get(ChequeBookRequest, created["id"]).status == "RETURNED"


def test_returned_request_goes_round_again(make, admin, client, sign_in):
    created = make()
    admin()
    version = under_review(client, created["id"])
    returned = act(client, created["id"], "return", version=version, reason="Fix name").json()
    sign_in("branch1")
    change = payload(version=returned["version"], customer_name="Ramesh K")
    assert client.post(f"{BRANCH}/{created['id']}/resubmit", json=change).status_code == 200
    admin()

    assert [r["status"] for r in client.get(URL, params={"pending_review": True}).json()] == [
        "RESUBMITTED"
    ]
    version = under_review(client, created["id"])
    body = act(client, created["id"], "approve", version=version, review_confirmed=True).json()
    assert body["status"] == "PRINT_READY"


def test_duplicate_across_branches_needs_a_reason_that_branches_do_not_see(
    make, admin, client, sign_in
):
    make("branch2")
    created = make("branch1")
    admin()
    version = under_review(client, created["id"])

    shown = client.get(f"{URL}/{created['id']}").json()["duplicates"]
    assert [d["branch_code"] for d in shown] == ["BR002"]
    approve = {"version": version, "review_confirmed": True}
    assert act(client, created["id"], "approve", **approve).status_code == 422
    response = act(client, created["id"], "approve", **approve, reason="Checked with BR002")
    assert response.status_code == 200
    sign_in("branch1")
    assert "BR002" not in client.get(f"{BRANCH}/{created['id']}").text


def test_dashboard_counts(make, admin, client, db):
    statuses = [s for group in ADMIN_DASHBOARD_GROUPS.values() for s in group] + ["REJECTED"]
    for status in statuses:
        db.get(ChequeBookRequest, make()["id"]).status = status
        db.commit()

    body = admin().get("/api/v1/admin/dashboard").json()

    assert body["counts"] == {
        "pending_review": 3,
        "print_ready": 2,
        "printing_pending": 1,
        "verification_pending": 1,
        "dispatched": 1,
        "received": 2,
    }
    assert len(body["recent"]) == 6


def test_unknown_request(admin):
    client = admin()

    assert client.get(f"{URL}/999999").status_code == 404
    assert act(client, 999999, "start-review").status_code == 404
