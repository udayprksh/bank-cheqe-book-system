from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError

from app.domain.printing import PrintSnapshot, book_sheets, sample_numbers, sheet_count
from app.infrastructure.models import (
    AuditEvent,
    ChequePrintCodeMapping,
    SerialAssignment,
    SerialSequenceControl,
)
from tests.test_serials import print_ready, user

URL = "/api/v1/admin/print-queue"


def snapshot(books: int, leaves: int) -> PrintSnapshot:
    return PrintSnapshot(
        "T", 1, ("1 Road",), "M", "A", "X", "Name", leaves, sample_numbers(books, leaves)
    )


@pytest.mark.parametrize(
    ("leaves", "sheets", "blank"), [(20, 7, 1), (25, 9, 2), (50, 17, 1), (100, 34, 2)]
)
def test_sheet_count_leaf_order_and_blank_positions(leaves, sheets, blank):
    assert sheet_count(leaves) == sheets
    one = snapshot(1, leaves)

    built = book_sheets(one, 1, "123")

    assert len(built) == sheets
    assert [len(s.leaves) for s in built] == [3] * sheets
    flat = [leaf for s in built for leaf in s.leaves]
    assert flat[-blank:] == [None] * blank
    assert [leaf.cheque_number for leaf in flat[:-blank]] == list(one.books[0])
    assert [leaf.position for leaf in built[0].leaves] == ["TOP", "MIDDLE", "BOTTOM"]


def test_each_book_starts_on_its_own_sheet():
    two = snapshot(2, 25)

    second = book_sheets(two, 2, "123")

    assert two.physical_sheet_count == 18
    assert second[0].sheet_number == 1
    assert second[0].leaves[0].cheque_number == "SAMPLE-0026"


def test_queue_lists_only_print_ready_requests(client, sign_in, db):
    ready = print_ready(db, "CC", books=2, leaves=25)
    sign_in("branch1")
    client.post(
        "/api/v1/branch/requests",
        json={
            "customer_name": "Waiting",
            "account_number": "2223456789012",
            "account_type": "SB",
            "book_count": 1,
            "leaves_per_book": 25,
            "cbs_verified": True,
        },
    )
    sign_in("admin")

    rows = client.get(URL).json()

    assert [r["request_no"] for r in rows] == [ready.request_no]
    assert rows[0]["sequence_group"] == "CA_FAMILY"
    assert (rows[0]["next_serial"], rows[0]["sheet_count"]) == (101, 18)


def test_details_take_branch_data_and_leave_codes_unconfigured(client, sign_in, db):
    request = print_ready(db, branch="branch2")
    sign_in("admin")

    body = client.get(f"{URL}/{request.id}").json()

    assert body["branch_address"] == [
        "2 Example Street",
        "Sample City, Sample District",
        "Sample State - 000002",
    ]
    assert body["micr_code"] == "TEST-MICR-002"
    assert body["account_code"] is None and body["transaction_code"] is None
    assert body["template"] == {
        "code": "CHQ-3UP",
        "version": 1,
        "calibration_status": "UNCALIBRATED",
    }
    assert body["production_output_enabled"] is False
    assert len(body["production_blockers"]) == 3


def test_codes_come_only_from_configuration_in_effect(client, sign_in, db):
    request = print_ready(db)
    admin = user(db, "admin")
    mapping = ChequePrintCodeMapping(
        account_type="SB",
        account_code="TEST-AC",
        transaction_code="TEST-TC",
        effective_from=datetime.now(UTC).date() + timedelta(days=30),
        active=True,
        approved_by=admin.id,
        approved_at=datetime.now(UTC),
    )
    db.add(mapping)
    db.commit()
    sign_in("admin")
    assert client.get(f"{URL}/{request.id}").json()["account_code"] is None

    mapping.effective_from = datetime(2020, 1, 1).date()
    db.commit()

    body = client.get(f"{URL}/{request.id}").json()
    assert (body["account_code"], body["transaction_code"]) == ("TEST-AC", "TEST-TC")
    # Production output stays off however complete the configuration is.
    assert body["production_output_enabled"] is False


def test_preview_uses_sample_numbers_and_changes_nothing(client, sign_in, db):
    request = print_ready(db, books=2)
    sign_in("admin")
    events = db.scalar(select(func.count()).select_from(AuditEvent))

    response = client.get(f"{URL}/{request.id}/preview?book=2")

    body = response.json()
    assert body["sample"] is True and len(body["sheets"]) == 9
    leaf = body["sheets"][0]["leaves"][0]
    assert leaf["cheque_number"] == "SAMPLE-0026"
    assert leaf["account_number"] == "••••••8901"
    assert leaf["customer_name"] == "Serial Test"
    assert body["sheets"][-1]["leaves"][1:] == [None, None]
    assert "1112345678901" not in response.text
    db.expire_all()
    assert db.scalar(select(func.count()).select_from(SerialAssignment)) == 0
    assert set(db.scalars(select(SerialSequenceControl.next_serial))) == {101}
    assert request.status == "PRINT_READY"
    # Only the sign-in above added to the audit; looking at the preview did not.
    assert db.scalar(select(func.count()).select_from(AuditEvent)) == events


def test_only_queued_requests_and_real_books_are_shown(client, sign_in, db):
    request = print_ready(db)
    sign_in("admin")

    assert client.get(f"{URL}/999999").status_code == 404
    assert client.get(f"{URL}/{request.id}/preview?book=2").status_code == 404
    db.execute(text("UPDATE cheque_book_requests SET status = 'REJECTED'"))
    db.expire_all()
    assert client.get(f"{URL}/{request.id}").status_code == 404


def test_branch_users_are_refused(client, sign_in, db):
    request = print_ready(db)
    sign_in("branch1")

    for path in ("", f"/{request.id}", f"/{request.id}/preview"):
        assert client.get(URL + path).status_code == 403


def test_there_is_no_print_action_yet(app):
    paths = app.openapi()["paths"]
    printing = {path: set(methods) for path, methods in paths.items() if "print" in path}

    assert printing == {
        "/api/v1/admin/print-queue": {"get"},
        "/api/v1/admin/print-queue/{request_id}": {"get"},
        "/api/v1/admin/print-queue/{request_id}/preview": {"get"},
    }


def test_a_template_cannot_be_called_calibrated_without_measurements(db):
    with pytest.raises(DBAPIError):
        with db.begin_nested():
            db.execute(
                text("UPDATE cheque_print_templates SET calibration_status = 'CALIBRATED'")
            )
