"""User management. There are no maintenance screens; these are run from the command line."""

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.application import audit
from app.domain.access import Role, UserStatus
from app.infrastructure.models import Branch, User, UserSession
from app.infrastructure.security import hash_password

MIN_PASSWORD_LENGTH = 8


def create_user(
    session: Session,
    *,
    username: str,
    full_name: str,
    password: str,
    role: Role,
    branch_code: str | None = None,
) -> User:
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"Password must be at least {MIN_PASSWORD_LENGTH} characters")
    if (role == Role.BRANCH) != bool(branch_code):
        raise ValueError("A branch user needs a branch; an admin must not have one")
    branch = None
    if branch_code:
        branch = session.scalar(select(Branch).where(Branch.branch_code == branch_code))
        if branch is None:
            raise ValueError(f"Unknown branch: {branch_code}")
    user = User(
        username=username.strip().lower(),
        full_name=full_name,
        password_hash=hash_password(password),
        role_code=role,
        branch=branch,
    )
    session.add(user)
    session.flush()
    audit.record(
        session,
        "USER_CREATED",
        entity_type="USER",
        entity_id=user.id,
        after={"role": role, "branch_code": branch_code},
        reason="command line",
    )
    return user


def set_status(session: Session, username: str, status: UserStatus) -> None:
    user = session.scalar(select(User).where(User.username == username.strip().lower()))
    if user is None:
        raise ValueError(f"Unknown user: {username}")
    before = user.status
    user.status = status
    user.failed_login_count = 0
    if status != UserStatus.ACTIVE:
        session.execute(delete(UserSession).where(UserSession.user_id == user.id))
    audit.record(
        session,
        "USER_STATUS_CHANGED",
        entity_type="USER",
        entity_id=user.id,
        before={"status": before},
        after={"status": status},
        reason="command line",
    )
