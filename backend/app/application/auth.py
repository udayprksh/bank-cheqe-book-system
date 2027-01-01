from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.application import audit
from app.config import get_settings
from app.domain.access import UserStatus
from app.infrastructure.models import User, UserSession
from app.infrastructure.security import hash_password, hash_token, new_token, verify_password

# Verified when the username is unknown, so response time does not reveal which names exist.
DUMMY_HASH = hash_password("no-such-user")


class LoginRejected(Exception):
    pass


def login(session: Session, username: str, password: str, origin: audit.Origin) -> tuple[str, User]:
    # The row lock stops parallel guesses from slipping past the failure counter.
    user = session.scalar(
        select(User).where(User.username == username.strip().lower()).with_for_update()
    )
    password_ok = verify_password(password, user.password_hash if user else DUMMY_HASH)

    def reject(reason: str) -> LoginRejected:
        # The attempted username is not recorded: people sometimes type a password there.
        audit.record(
            session,
            "LOGIN_FAILED",
            actor_id=user.id if user else None,
            entity_type="USER",
            entity_id=user.id if user else None,
            reason=reason,
            origin=origin,
        )
        session.commit()
        return LoginRejected()

    if user is None:
        raise reject("unknown user")
    if user.status != UserStatus.ACTIVE:
        raise reject(f"account {user.status.lower()}")
    if user.branch is not None and not user.branch.active:
        raise reject("branch inactive")
    if not password_ok:
        user.failed_login_count += 1
        if user.failed_login_count >= get_settings().max_failed_logins:
            user.status = UserStatus.LOCKED
            audit.record(
                session,
                "ACCOUNT_LOCKED",
                actor_id=user.id,
                entity_type="USER",
                entity_id=user.id,
                reason="too many failed logins",
                origin=origin,
            )
        raise reject("wrong password")

    user.failed_login_count = 0
    token = new_token()
    now = datetime.now(UTC)
    session.add(
        UserSession(token_hash=hash_token(token), user_id=user.id, created_at=now, last_seen_at=now)
    )
    audit.record(
        session, "LOGIN", actor_id=user.id, entity_type="USER", entity_id=user.id, origin=origin
    )
    session.commit()
    return token, user


def user_for_token(session: Session, token: str) -> User | None:
    """Return the signed-in user and extend the idle window, or None."""
    current = session.get(UserSession, hash_token(token))
    if current is None:
        return None
    settings = get_settings()
    now = datetime.now(UTC)
    user = current.user
    expired = (
        now - current.last_seen_at > timedelta(minutes=settings.session_idle_minutes)
        or now - current.created_at > timedelta(hours=settings.session_max_hours)
    )
    # Status is checked on every request, so deactivation takes effect at once.
    blocked = user.status != UserStatus.ACTIVE or (user.branch and not user.branch.active)
    if expired or blocked:
        session.delete(current)
        session.commit()
        return None
    # Logout or deactivation may have removed the row since it was read. An ORM flush raises
    # then, so update by key and treat "no row" as signed out.
    saved = session.execute(
        update(UserSession)
        .where(UserSession.token_hash == current.token_hash)
        .values(last_seen_at=now)
    )
    session.commit()
    return user if saved.rowcount else None


def logout(session: Session, token: str, user: User, origin: audit.Origin) -> None:
    session.execute(delete(UserSession).where(UserSession.token_hash == hash_token(token)))
    audit.record(
        session, "LOGOUT", actor_id=user.id, entity_type="USER", entity_id=user.id, origin=origin
    )
    session.commit()
