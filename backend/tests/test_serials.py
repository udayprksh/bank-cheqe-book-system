import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError

from app.application import audit, requests, review, serials
from app.domain.requests import RequestStatus
from app.domain.serials import SequenceGroup, book_ranges, group_for
from app.infrastructure.models import AuditEvent, SerialAssignment, User
from tests.conftest import elevated

URL = "/api/v1/admin/serial-sequences"
ORIGIN = audit.Origin()


def user(db, name: str) -> User:
    return db.scalar(select(User).where(User.username == name))


def print_ready(db, account_type="SB", books=1, leaves=25, branch="branch1"):
    admin = user(db, "admin")
    details = requests.RequestDetails("Serial Test", account_type, books, leaves, None, None)
    request = requests.submit(db, user(db, branch), details, "1112345678901", ORIGIN)
    version = review.start_review(db, admin, request.id, ORIGIN).version
    return review.decide(
        db, admin, request.id, version, RequestStatus.APPROVED, "test", ORIGIN
    )


def allocate(db, request):
    rows = serials.allocate(db, user(db, "admin"), request.id, ORIGIN)
    db.commit()
    return [(row.serial_start, row.serial_end) for row in rows]


def counters(db) -> dict[str, int]:
    db.expire_all()
    return {c.sequence_group: c.next_serial for c in serials.sequences(db)}


def change(client, group, action, version=1, reason="Stationery check"):
    return client.post(f"{URL}/{group}/{action}", json={"version": version, "reason": reason})


def test_ranges_are_consecutive_and_products_map_to_two_groups():
    assert book_ranges(101, 3, 25) == [(101, 125), (126, 150), (151, 175)]
    assert group_for("SB") == SequenceGroup.SB
    assert {group_for(t) for t in ("CA", "CC", "OD")} == {SequenceGroup.CA_FAMILY}
    with pytest.raises(ValueError):
        group_for("FD")


def test_each_book_gets_its_own_ledger_row(db):
    request = print_ready(db, books=3)

    assert allocate(db, request) == [(101, 125), (126, 150), (151, 175)]

    rows = db.scalars(select(SerialAssignment).order_by(SerialAssignment.book_sequence)).all()
    assert [row.book_sequence for row in rows] == [1, 2, 3]
    assert len({row.assignment_no for row in rows}) == 3
    assert rows[0].branch_id == request.branch_id
    assert rows[0].masked_account_no == "••••••8901"
    assert rows[0].allocation_status == "ALLOCATED"
    assert counters(db) == {"SB": 176, "CA_FAMILY": 101}
    event = db.scalar(select(AuditEvent).where(AuditEvent.event_type == "SERIALS_ALLOCATED"))
    assert event.after_json["ranges"] == [[101, 125], [126, 150], [151, 175]]
    assert "8901" not in str(event.after_json)


def test_ca_cc_and_od_share_one_counter_across_branches(db):
    ranges = [
        allocate(db, print_ready(db, "CA", leaves=20)),
        allocate(db, print_ready(db, "CC", leaves=50, branch="branch2")),
        allocate(db, print_ready(db, "OD", leaves=25)),
        allocate(db, print_ready(db, "SB", leaves=100, branch="branch2")),
    ]

    assert ranges == [[(101, 120)], [(121, 170)], [(171, 195)], [(101, 200)]]
    assert counters(db) == {"SB": 201, "CA_FAMILY": 196}


def test_only_a_print_ready_request_is_allocated_and_only_once(db):
    details = requests.RequestDetails("Not Approved", "SB", 1, 25, None, None)
    submitted = requests.submit(db, user(db, "branch1"), details, "1112345678901", ORIGIN)
    with pytest.raises(serials.AllocationRefused, match="print-ready"):
        allocate(db, submitted)

    ready = print_ready(db)
    allocate(db, ready)
    with pytest.raises(serials.AllocationRefused, match="already"):
        allocate(db, ready)
    assert counters(db) == {"SB": 126, "CA_FAMILY": 101}


def test_a_rolled_back_allocation_consumes_nothing(db):
    request = print_ready(db, books=2)

    serials.allocate(db, user(db, "admin"), request.id, ORIGIN)
    db.rollback()

    assert counters(db)["SB"] == 101
    assert db.scalar(select(func.count()).select_from(SerialAssignment)) == 0


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE serial_assignment_ledger SET serial_start = 500, serial_end = 524",
        "UPDATE serial_assignment_ledger SET masked_account_no = 'x'",
        "DELETE FROM serial_assignment_ledger",
        "TRUNCATE serial_assignment_ledger",
        "UPDATE serial_sequence_controls SET last_allocated_serial = 100, next_serial = 101",
        "DELETE FROM serial_sequence_controls WHERE sequence_group = 'CA_FAMILY'",
        # Overlaps the allocated 101-125 in the same group.
        "INSERT INTO serial_assignment_ledger (assignment_no, request_id, book_sequence, "
        "branch_id, account_reference, masked_account_no, account_type, sequence_group, "
        "serial_start, serial_end, leaves_count, allocated_by, allocation_status) "
        "SELECT 'SA-X', request_id, 2, branch_id, account_reference, masked_account_no, "
        "account_type, sequence_group, 125, 149, 25, allocated_by, 'ALLOCATED' "
        "FROM serial_assignment_ledger",
    ],
)
def test_the_database_refuses_tampering_and_overlap(db, statement):
    allocate(db, print_ready(db))

    with elevated(db), pytest.raises(DBAPIError):
        with db.begin_nested():
            db.execute(text(statement))


def test_only_the_lifecycle_status_may_change(db):
    allocate(db, print_ready(db))

    db.execute(text("UPDATE serial_assignment_ledger SET allocation_status = 'VOID'"))

    assert db.scalar(select(SerialAssignment.allocation_status)) == "VOID"


def test_admin_sees_two_sequences_and_an_empty_history(client, sign_in):
    sign_in("admin")

    body = client.get(URL).json()

    assert [(s["group"], s["account_types"]) for s in body] == [
        ("SB", ["SB"]),
        ("CA_FAMILY", ["CA", "CC", "OD"]),
    ]
    assert {(s["last_allocated_serial"], s["next_serial"]) for s in body} == {(100, 101)}
    assert client.get(f"{URL}/allocations").json() == []


def test_history_lists_allocations_with_masked_accounts(client, sign_in, db):
    allocate(db, print_ready(db, "CC", books=2, leaves=20))
    sign_in("admin")

    rows = client.get(f"{URL}/allocations").json()

    assert [(r["serial_start"], r["serial_end"], r["book_sequence"]) for r in rows] == [
        (121, 140, 2),
        (101, 120, 1),
    ]
    assert rows[0]["branch_code"] == "BR001"
    assert rows[0]["sequence_group"] == "CA_FAMILY"
    assert "1112345678901" not in str(rows)


def test_pause_blocks_allocation_until_resumed(client, sign_in, db):
    request = print_ready(db)
    sign_in("admin")

    paused = change(client, "SB", "pause").json()
    assert (paused["active"], paused["version"], paused["next_serial"]) == (False, 2, 101)
    assert paused["updated_by"] == "Head Office Admin"
    with pytest.raises(serials.AllocationRefused, match="paused"):
        allocate(db, request)
    db.rollback()

    resumed = change(client, "SB", "resume", version=2, reason="Resolved")
    assert resumed.json()["active"] is True
    assert allocate(db, request) == [(101, 125)]
    events = db.scalars(
        select(AuditEvent)
        .where(AuditEvent.entity_type == "SERIAL_SEQUENCE")
        .order_by(AuditEvent.id)
    ).all()
    assert [(e.event_type, e.reason) for e in events] == [
        ("SERIAL_SEQUENCE_PAUSED", "Stationery check"),
        ("SERIAL_SEQUENCE_RESUMED", "Resolved"),
    ]


def test_pause_needs_a_reason_and_a_current_version(client, sign_in):
    sign_in("admin")

    assert change(client, "SB", "pause", reason="   ").status_code == 422
    assert change(client, "SB", "pause", version=9).status_code == 409
    assert change(client, "SB", "resume").status_code == 409
    assert change(client, "OD", "pause").status_code == 422


def test_branch_users_are_refused(client, sign_in):
    sign_in("branch1")

    assert client.get(URL).status_code == 403
    assert client.get(f"{URL}/allocations").status_code == 403
    assert change(client, "SB", "pause").status_code == 403


def test_no_route_can_allocate_adjust_or_reset(app):
    paths = {path for path in app.openapi()["paths"] if "serial" in path}

    assert paths == {
        "/api/v1/admin/serial-sequences",
        "/api/v1/admin/serial-sequences/allocations",
        "/api/v1/admin/serial-sequences/{group}/pause",
        "/api/v1/admin/serial-sequences/{group}/resume",
    }
