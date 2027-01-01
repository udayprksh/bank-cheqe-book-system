"""The application account and the protections in the database.

Account tests log in for real as the restricted account. Integrity tests run as the administrator,
to show that the triggers hold even where permissions would not stop the change.
"""

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.application import serials
from app.config import get_settings
from app.infrastructure.database import get_engine
from app.infrastructure.db_permissions import TABLES
from app.infrastructure.models import ChequeBook, PrintJob, SerialAssignment
from app.seed import seed_demo
from tests.conftest import ALEMBIC_INI, elevated
from tests.test_print_jobs import check, print_once, release, result
from tests.test_serials import ORIGIN, allocate, print_ready, user


def refused(db, statement: str, match: str | None = None) -> None:
    with pytest.raises(DBAPIError, match=match):
        with db.begin_nested():
            db.execute(text(statement))


def test_the_application_connects_as_a_restricted_account():
    with get_engine().connect() as connection:
        row = connection.execute(
            text(
                "SELECT rolname, rolsuper, rolcreatedb, rolcreaterole, rolbypassrls,"
                " rolreplication FROM pg_roles WHERE rolname = session_user"
            )
        ).one()
        owned = connection.execute(
            text("SELECT count(*) FROM pg_class WHERE relowner = session_user::regrole")
        ).scalar()
        memberships = connection.execute(
            text("SELECT count(*) FROM pg_auth_members WHERE member = session_user::regrole")
        ).scalar()

    assert row[0] == get_settings().postgres_app_user
    assert not any(row[1:])
    assert owned == 0 and memberships == 0


@pytest.mark.parametrize(
    "statement",
    [
        "ALTER TABLE audit_events DISABLE TRIGGER ALL",
        "ALTER TABLE cheque_books DISABLE TRIGGER cheque_books_protected",
        "DROP TRIGGER print_jobs_protected ON print_jobs",
        "SET session_replication_role = replica",
        "CREATE TABLE extra (id int)",
        "CREATE TEMPORARY TABLE extra (id int)",
        "ALTER TABLE users ADD COLUMN extra int",
        "ALTER TABLE print_jobs DROP CONSTRAINT ck_print_jobs_locked",
        "DROP TABLE dispatch_slips",
        "CREATE SCHEMA extra",
        "CREATE OR REPLACE FUNCTION reject_append_only_change() RETURNS trigger "
        "LANGUAGE plpgsql AS 'BEGIN RETURN NEW; END'",
        "SELECT setval('request_no_seq', 1)",
        "CREATE ROLE intruder",
        "UPDATE alembic_version SET version_num = '0001'",
        "UPDATE cheque_print_templates SET active = false",
        "UPDATE serial_assignment_ledger SET serial_start = 500",
        "DELETE FROM cheque_books",
        "DELETE FROM serial_assignment_ledger",
        "DELETE FROM cheque_book_requests",
        "DELETE FROM print_jobs",
        "DELETE FROM audit_events",
        "TRUNCATE dispatches",
    ],
)
def test_the_application_account_is_refused(statement):
    with get_engine().connect() as connection, Session(connection) as session:
        refused(session, statement, "permission denied|must be owner|must be able to")
        session.rollback()


def test_every_table_has_an_explicit_permission_list():
    with get_engine().connect() as connection:
        tables = connection.execute(
            text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
        ).scalars()
        assert set(tables) == set(TABLES)


@pytest.fixture
def printed(client, sign_in, db) -> PrintJob:
    """One request taken through Print Once."""
    request = print_ready(db, books=2)
    sign_in("admin")
    assert print_once(client, request).status_code == 200
    return db.scalar(select(PrintJob))


@pytest.mark.parametrize(
    "statement",
    [
        "DELETE FROM cheque_books",
        "TRUNCATE cheque_books CASCADE",
        "UPDATE cheque_books SET serial_assignment_id = serial_assignment_id + 100",
        "UPDATE cheque_books SET request_id = request_id + 1",
        "UPDATE cheque_books SET print_job_id = print_job_id + 1",
        "UPDATE cheque_books SET book_status = 'VERIFIED'",
        "UPDATE cheque_books SET book_status = 'DISPATCHED'",
        "UPDATE serial_assignment_ledger SET allocation_status = 'VERIFIED'",
        "UPDATE serial_assignment_ledger SET allocation_status = 'RECEIVED'",
        "UPDATE cheque_book_requests SET account_type = 'CA'",
        "UPDATE cheque_book_requests SET encrypted_account_no = '\\x00'",
        "UPDATE cheque_book_requests SET account_no_hash = 'x'",
        "UPDATE cheque_book_requests SET account_last4 = '0000'",
        "UPDATE cheque_book_requests SET branch_id = branch_id + 1",
        "UPDATE cheque_book_requests SET book_count = 3",
        "UPDATE cheque_book_requests SET leaves_per_book = 50",
        "UPDATE cheque_book_requests SET customer_name = 'Someone Else'",
        "INSERT INTO print_verifications (print_job_id, request_id, verified_by, verified_at,"
        " outcome, checklist_json) SELECT id, request_id + 1, authorization_consumed_by, now(),"
        " 'PASS', '{}' FROM print_jobs",
    ],
)
def test_allocated_records_cannot_be_altered(printed, db, statement):
    if "request_id + 1" in statement:
        print_ready(db)  # So that the other request exists.
    with elevated(db):
        refused(db, statement)


@pytest.mark.parametrize(
    ("first", "back"),
    [("PRINTED", "ALLOCATED"), ("VOID", "ALLOCATED"), ("VOID", "PRINTED")],
)
def test_a_ledger_row_cannot_be_rolled_back(db, first, back):
    allocate(db, print_ready(db))
    db.execute(text(f"UPDATE serial_assignment_ledger SET allocation_status = '{first}'"))

    refused(db, f"UPDATE serial_assignment_ledger SET allocation_status = '{back}'", "cannot")


def test_a_ledger_row_must_match_its_request(db):
    allocate(db, print_ready(db))
    copy = (
        "INSERT INTO serial_assignment_ledger (assignment_no, request_id, book_sequence,"
        " branch_id, account_reference, masked_account_no, account_type, sequence_group,"
        " serial_start, serial_end, leaves_count, allocated_by, allocation_status)"
        " SELECT 'SA-X', request_id, 2, {branch}, account_reference, masked_account_no,"
        " account_type, sequence_group, 500, 524, 25, allocated_by, 'ALLOCATED'"
        " FROM serial_assignment_ledger"
    )
    with elevated(db):
        refused(db, copy.format(branch="branch_id + 1"), "must match the request")


def test_request_details_may_change_before_allocation(db):
    print_ready(db)

    db.execute(text("UPDATE cheque_book_requests SET leaves_per_book = 50"))


@pytest.fixture
def prepared(client, sign_in, db, printed):
    """Verified books of BR001, and a second request not yet verified."""
    request = printed.request
    assert release(client, request).status_code == 200
    assert result(client, request, sheets=18).status_code == 200
    assert check(client, request).status_code == 200
    other = print_ready(db)
    assert print_once(client, other).status_code == 200
    return request, other


ITEM = (
    "INSERT INTO dispatch_items (dispatch_id, cheque_book_id, serial_assignment_id,"
    " serial_start_snapshot, serial_end_snapshot)"
    " SELECT {dispatch}, b.id, {assignment}, {start}, l.serial_end FROM cheque_books b"
    " JOIN serial_assignment_ledger l ON l.id = b.serial_assignment_id WHERE b.id = {book}"
)


def test_dispatch_items_and_books_stay_consistent(client, db, prepared):
    verified, unverified = prepared
    books = db.scalars(select(ChequeBook).order_by(ChequeBook.id)).all()
    mine, waiting = books[0], books[-1]
    with elevated(db):
        db.execute(
            text(
                "INSERT INTO dispatches (dispatch_no, slip_no, branch_id,"
                " delivery_address_snapshot, status, version, mode, dispatch_date, created_by,"
                " created_at) SELECT 'D-' || id, 'S-' || id, id, '[]', 'PREPARED', 1, 'COURIER',"
                " current_date, (SELECT min(id) FROM users), now() FROM branches"
            )
        )
        own, other_branch = db.execute(
            text("SELECT id FROM dispatches ORDER BY branch_id")
        ).scalars()
        join = "UPDATE cheque_books SET dispatch_id = {} WHERE id = {}"

        refused(db, join.format(other_branch, mine.id), "own branch")
        refused(db, join.format(own, waiting.id), "verified book")
        values = dict(
            dispatch=own,
            book=mine.id,
            assignment=mine.serial_assignment_id,
            start="l.serial_start",
        )
        refused(db, ITEM.format(**values), "must match")  # The book has not joined yet.
        db.execute(text(join.format(own, mine.id)))
        refused(db, ITEM.format(**values | {"start": "l.serial_start + 1"}), "must match")
        refused(db, ITEM.format(**values | {"assignment": books[1].serial_assignment_id}), "match")
        refused(db, ITEM.format(**values | {"dispatch": other_branch}), "must match")
        refused(db, join.format(other_branch, mine.id), "once set")
        # A parcel that has not left cannot mark its books as gone.
        refused(db, f"UPDATE cheque_books SET book_status = 'DISPATCHED' WHERE id = {mine.id}")
        db.execute(text(ITEM.format(**values)))


def test_print_once_needs_the_branch_micr_code(client, sign_in, db):
    request = print_ready(db)
    sign_in("admin")
    for missing in ("NULL", "'  '"):
        db.execute(text(f"UPDATE branches SET micr_code = {missing} WHERE branch_code = 'BR001'"))
        db.commit()
        db.expire_all()

        details = client.get(f"/api/v1/admin/print-queue/{request.id}").json()
        response = print_once(client, request)

        assert details["print_once_blocker"] == "The branch has no MICR code in Branch Master"
        assert response.status_code == 409
        assert "MICR" in response.json()["error"]["message"]
    assert db.scalar(select(func.count()).select_from(SerialAssignment)) == 0
    assert serials.sequences(db)[0].next_serial == 101


def test_the_database_refuses_a_print_job_without_micr(db, printed):
    statement = (
        "INSERT INTO print_jobs SELECT (jsonb_populate_record(j, jsonb_build_object("
        "'id', j.id + 100, 'job_number', 'PJ-X', 'request_id', {request},"
        " 'branch_micr_code_snapshot', {micr}))).* FROM print_jobs j"
    )
    other = print_ready(db)
    with elevated(db):
        refused(db, statement.format(request=other.id, micr="''"), "MICR")
        refused(db, statement.format(request=other.id, micr="'NOT-THE-BRANCH'"), "MICR")


def test_rolling_back_to_0007_and_forward_keeps_the_records():
    """On committed records in the test database, as an upgrade of real data would be."""
    config = Config(ALEMBIC_INI)
    count = "SELECT (SELECT count(*) FROM serial_assignment_ledger), (SELECT count(*) FROM users)"
    try:
        with Session(get_engine()) as session:
            seed_demo(session)
            session.commit()
            serials.allocate(session, user(session, "admin"), print_ready(session).id, ORIGIN)
            session.commit()
            before = session.execute(text(count)).one()

        for move, revision in ((command.downgrade, "0007"), (command.upgrade, "head")):
            move(config, revision)
            with get_engine().connect() as connection:
                assert connection.execute(text(count)).one() == before
    finally:
        command.downgrade(config, "base")
        command.upgrade(config, "head")
