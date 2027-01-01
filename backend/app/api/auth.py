from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.api.deps import SESSION_COOKIE, current_user, origin_of
from app.application import auth
from app.config import get_settings
from app.infrastructure.database import get_session
from app.infrastructure.models import User

router = APIRouter(prefix="/auth", tags=["auth"])

# One message for every failure, so it reveals nothing about the account.
LOGIN_FAILED = "Invalid username or password, or the account is not active"


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=1, max_length=128)


class BranchOut(BaseModel):
    code: str
    name: str


class UserOut(BaseModel):
    username: str
    full_name: str
    role: Literal["BRANCH", "ADMIN"]
    branch: BranchOut | None

    @classmethod
    def of(cls, user: User) -> "UserOut":
        branch = user.branch
        return cls(
            username=user.username,
            full_name=user.full_name,
            role=user.role_code,
            branch=BranchOut(code=branch.branch_code, name=branch.branch_name) if branch else None,
        )


@router.post("/login")
def login(
    body: LoginRequest,
    request: Request,
    response: Response,
    session: Session = Depends(get_session),
) -> UserOut:
    try:
        token, user = auth.login(session, body.username, body.password, origin_of(request))
    except auth.LoginRejected:
        raise HTTPException(401, LOGIN_FAILED) from None
    response.set_cookie(
        SESSION_COOKIE,
        token,
        httponly=True,
        samesite="strict",
        secure=get_settings().app_env != "development",
        path="/api",
    )
    return UserOut.of(user)


@router.get("/me")
def me(user: User = Depends(current_user)) -> UserOut:
    return UserOut.of(user)


@router.post("/logout", status_code=204)
def logout(
    request: Request,
    response: Response,
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
) -> None:
    auth.logout(session, request.cookies[SESSION_COOKIE], user, origin_of(request))
    response.delete_cookie(SESSION_COOKIE, path="/api")
