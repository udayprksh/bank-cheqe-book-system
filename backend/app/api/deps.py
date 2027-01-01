"""Authentication, role and branch-scope rules shared by all protected routes."""

from collections.abc import Callable

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.application import audit, auth
from app.domain.access import Role
from app.infrastructure.database import get_session
from app.infrastructure.models import User

SESSION_COOKIE = "cheque_session"
APP_HEADER = "X-Requested-With"
APP_HEADER_VALUE = "cheque-app"


def require_app_header(request: Request) -> None:
    """CSRF protection: another site cannot add a custom header without a CORS grant."""
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        if request.headers.get(APP_HEADER) != APP_HEADER_VALUE:
            raise HTTPException(403, "Request not allowed")


def origin_of(request: Request) -> audit.Origin:
    return audit.Origin(
        ip_address=request.client.host if request.client else None,
        correlation_id=getattr(request.state, "request_id", None),
    )


def current_user(request: Request, session: Session = Depends(get_session)) -> User:
    token = request.cookies.get(SESSION_COOKIE)
    user = auth.user_for_token(session, token) if token else None
    if user is None:
        raise HTTPException(401, "Please sign in")
    return user


def require_role(role: Role) -> Callable[..., User]:
    def check(
        request: Request,
        user: User = Depends(current_user),
        session: Session = Depends(get_session),
    ) -> User:
        if user.role_code != role:
            audit.record(
                session,
                "ACCESS_DENIED",
                actor_id=user.id,
                entity_type="ENDPOINT",
                reason=f"{request.method} {request.url.path}"[:500],
                origin=origin_of(request),
            )
            session.commit()
            raise HTTPException(403, "You do not have access to this function")
        return user

    return check


require_admin = require_role(Role.ADMIN)
require_branch_user = require_role(Role.BRANCH)


def branch_scope(user: User = Depends(require_branch_user)) -> int:
    """The only source of a branch user's branch_id. Never take it from the request."""
    return user.branch_id
