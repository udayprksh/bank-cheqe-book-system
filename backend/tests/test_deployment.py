from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app import main
from app.application import branches
from app.infrastructure.models import AuditEvent, Branch
from tests.test_print_jobs import print_once, release
from tests.test_serials import print_ready

HEADER = ",".join(branches.COLUMNS)
NEW = "BR900,North Branch,9 Test Lane,City,District,State,000009,,TEST-MICR-900,yes"


def load(db, *rows, header=HEADER):
    return branches.load(db, [header, *rows])


def events(db, event: str) -> int:
    return db.scalar(select(func.count()).where(AuditEvent.event_type == event))


def test_branches_are_added_and_updated_with_an_audit_record(db):
    assert load(db, NEW) == (1, 0)
    assert load(db, NEW) == (0, 0)
    assert load(db, NEW.replace("9 Test Lane", "10 Test Lane")) == (0, 1)

    branch = db.scalar(select(Branch).where(Branch.branch_code == "BR900"))
    assert (branch.address_line1, branch.address_line2, branch.active) == ("10 Test Lane", None, True)
    assert (events(db, "BRANCH_CREATED"), events(db, "BRANCH_UPDATED")) == (1, 1)


@pytest.mark.parametrize(
    ("rows", "message"),
    [
        ([NEW.replace("North Branch", "")], "missing branch_name"),
        ([NEW.replace("BR900", "X" * 11)], "longer than 10"),
        ([NEW.replace(",yes", ",maybe")], "yes or no"),
        ([NEW, NEW], "appears twice"),
    ],
)
def test_a_bad_file_is_refused(db, rows, message):
    with pytest.raises(ValueError, match=message):
        load(db, *rows)


def test_unknown_columns_are_refused(db):
    with pytest.raises(ValueError, match="columns must be"):
        load(db, NEW, header=HEADER.replace("micr_code", "micr"))


@pytest.mark.parametrize(("environment", "status"), [("production", 404), ("development", 200)])
def test_the_api_description_is_served_only_in_development(monkeypatch, environment, status):
    settings = SimpleNamespace(app_env=environment, log_level="INFO")
    monkeypatch.setattr(main, "get_settings", lambda: settings)
    with TestClient(main.create_app()) as client:
        assert client.get("/api/docs").status_code == status
        assert client.get("/api/openapi.json").status_code == status


def test_a_print_job_keeps_the_branch_details_it_was_made_with(client, sign_in, db):
    """UAT-28."""
    request = print_ready(db)
    sign_in("admin")
    print_once(client, request)
    main_branch = "BR001,Main Branch,99 Moved Road,City,District,State,000099,,CHANGED,yes"
    assert load(db, main_branch) == (0, 1)
    db.commit()
    db.refresh(request)

    leaf = release(client, request).json()["books"][0][0]["leaves"][0]

    assert leaf["branch_address"][0] == "1 Sample Road"
    assert leaf["micr_code"] == "TEST-MICR-001"
