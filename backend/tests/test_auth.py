from datetime import timedelta

import pytest
from sqlalchemy import event, select, text, update
from sqlalchemy.exc import DBAPIError, IntegrityError

from app.application import users
from app.domain.access import Role, UserStatus
from app.infrastructure.models import AuditEvent, Branch, User, UserSession
from app.infrastructure.security import hash_password, verify_password
from tests.conftest import elevated


def events(db, event_type: str) -> list[AuditEvent]:
    return list(db.scalars(select(AuditEvent).where(AuditEvent.event_type == event_type)))


def find_user(db, username: str) -> User:
    return db.scalar(select(User).where(User.username == username))


def test_password_is_hashed_and_salted(db):
    stored = find_user(db, "branch1").password_hash

    assert "Branch@123" not in stored
    assert stored != hash_password("Branch@123")
    assert verify_password("Branch@123", stored)
    assert not verify_password("branch@123", stored)


def test_branch_login_and_me(client, sign_in, db):
    before = len(events(db, "LOGIN"))

    response = sign_in("branch1")

    assert response.status_code == 200
    assert response.json() == {
        "username": "branch1",
        "full_name": "Branch User",
        "role": "BRANCH",
        "branch": {"code": "BR001", "name": "Main Branch"},
    }
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie
    assert client.get("/api/v1/auth/me").json()["username"] == "branch1"
    assert len(events(db, "LOGIN")) == before + 1


def test_admin_login_has_no_branch(sign_in):
    body = sign_in("admin").json()

    assert body["role"] == "ADMIN"
    assert body["branch"] is None


@pytest.mark.parametrize("username", ["branch1", "nobody"])
def test_bad_credentials_give_one_message(sign_in, username):
    response = sign_in(username, "wrong-password")

    assert response.status_code == 401
    assert response.json()["error"]["message"] == (
        "Invalid username or password, or the account is not active"
    )
    assert "set-cookie" not in response.headers


@pytest.mark.parametrize("status", [UserStatus.INACTIVE, UserStatus.LOCKED])
def test_blocked_user_cannot_sign_in(sign_in, db, status):
    users.set_status(db, "branch1", status)
    db.commit()

    assert sign_in("branch1").status_code == 401


def test_session_removed_while_a_request_is_in_flight(client, sign_in, db):
    """Logout or deactivation can remove the session between its lookup and the last-seen save."""
    sign_in("branch1")
    removed = []

    def remove_session_first(connection, cursor, statement, parameters, context, executemany):
        if statement.startswith("UPDATE user_sessions"):
            cursor.execute("DELETE FROM user_sessions")
            removed.append(cursor.rowcount)

    event.listen(db.get_bind(), "before_cursor_execute", remove_session_first)
    try:
        response = client.get("/api/v1/auth/me")
    finally:
        event.remove(db.get_bind(), "before_cursor_execute", remove_session_first)

    assert removed == [1]
    assert response.status_code == 401
    assert response.json()["error"]["message"] == "Please sign in"


def test_deactivation_ends_an_open_session(client, sign_in, db):
    sign_in("branch1")
    # Bypass set_status, which also deletes sessions, to prove the per-request check.
    find_user(db, "branch1").status = UserStatus.INACTIVE
    db.commit()

    assert client.get("/api/v1/auth/me").status_code == 401


def test_inactive_branch_blocks_its_users(sign_in, db):
    db.execute(update(Branch).where(Branch.branch_code == "BR001").values(active=False))
    db.commit()

    assert sign_in("branch1").status_code == 401


def test_five_failures_lock_the_account(sign_in, db):
    for _ in range(5):
        sign_in("branch1", "wrong-password")

    assert find_user(db, "branch1").status == UserStatus.LOCKED
    assert sign_in("branch1").status_code == 401
    assert events(db, "ACCOUNT_LOCKED")


def test_success_resets_the_failure_count(sign_in, db):
    for _ in range(4):
        sign_in("branch1", "wrong-password")

    assert sign_in("branch1").status_code == 200
    assert find_user(db, "branch1").failed_login_count == 0


def test_logout_revokes_the_token(client, sign_in, db):
    sign_in("branch1")
    token = client.cookies["cheque_session"]

    assert client.post("/api/v1/auth/logout").status_code == 204

    client.cookies.set("cheque_session", token)
    assert client.get("/api/v1/auth/me").status_code == 401
    assert events(db, "LOGOUT")


@pytest.mark.parametrize(
    ("column", "age"),
    [("last_seen_at", timedelta(minutes=31)), ("created_at", timedelta(hours=9))],
)
def test_session_expires(client, sign_in, db, column, age):
    sign_in("branch1")
    current = db.scalar(select(UserSession))
    setattr(current, column, getattr(current, column) - age)
    db.commit()

    assert client.get("/api/v1/auth/me").status_code == 401


def test_post_without_app_header_is_refused(client):
    response = client.post(
        "/api/v1/auth/login",
        json={"username": "branch1", "password": "Branch@123"},
        headers={"X-Requested-With": ""},
    )

    assert response.status_code == 403


def test_login_rejects_extra_fields(client):
    response = client.post(
        "/api/v1/auth/login",
        json={"username": "branch1", "password": "Branch@123", "branch_id": 2},
    )

    assert response.status_code == 422


def test_branch_user_needs_a_branch(db):
    with pytest.raises(ValueError):
        users.create_user(
            db, username="x", full_name="X", password="long-enough", role=Role.BRANCH
        )


def test_database_refuses_admin_with_a_branch(db):
    find_user(db, "admin").branch_id = find_user(db, "branch1").branch_id

    with pytest.raises(IntegrityError):
        db.commit()


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE audit_events SET reason = 'changed'",
        "DELETE FROM audit_events",
        "TRUNCATE audit_events",
    ],
)
def test_audit_events_are_append_only(db, statement):
    # As the administrator: the trigger holds even past the account permissions.
    with elevated(db), pytest.raises(DBAPIError, match="append-only"):
        with db.begin_nested():
            db.execute(text(statement))
