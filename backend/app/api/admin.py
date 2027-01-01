"""Head Office routes. Every one requires the ADMIN role."""

from datetime import date, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy.orm import Session

from app.api import free_text
from app.api.deps import origin_of, require_admin
from app.api.schemas import HistoryEntry, Summary
from app.application import review
from app.application.requests import RequestConflict, RequestNotFound
from app.domain.requests import RequestStatus
from app.infrastructure.database import get_session
from app.infrastructure.models import ChequeBookRequest, User

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])


class BranchOption(BaseModel):
    code: str
    name: str


class AdminSummary(Summary):
    branch_code: str
    branch_name: str

    @classmethod
    def values(cls, r: ChequeBookRequest) -> dict:
        return Summary.values(r) | {
            "branch_code": r.branch.branch_code,
            "branch_name": r.branch.branch_name,
        }


class Duplicate(BaseModel):
    request_no: str
    branch_code: str
    status: str


class AdminDetail(AdminSummary):
    remarks: str | None
    authorization_reference: str | None
    cbs_checked_at: datetime
    version: int
    duplicates: list[Duplicate]
    history: list[HistoryEntry]

    @classmethod
    def of(cls, session: Session, r: ChequeBookRequest) -> "AdminDetail":
        return cls(
            **AdminSummary.values(r),
            remarks=r.remarks,
            authorization_reference=r.authorization_reference,
            cbs_checked_at=r.cbs_checked_at,
            version=r.version,
            duplicates=[
                Duplicate(
                    request_no=d.request_no, branch_code=d.branch.branch_code, status=d.status
                )
                for d in review.open_duplicates(session, r)
            ],
            history=[
                HistoryEntry(
                    from_status=h.from_status,
                    to_status=h.to_status,
                    actor=h.actor.full_name,
                    reason=h.reason,
                    occurred_at=h.occurred_at,
                )
                for h in r.history
            ],
        )


class Counts(BaseModel):
    pending_review: int
    print_ready: int
    printing_pending: int
    verification_pending: int
    dispatched: int
    received: int


class Dashboard(BaseModel):
    counts: Counts
    recent: list[AdminSummary]


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: int
    reason: str | None = Field(default=None, max_length=500)

    @field_validator("reason")
    @classmethod
    def blank_is_none(cls, value: str | None) -> str | None:
        return (value or "").strip() or None
    no_account = field_validator("reason")(free_text.check)


class Approval(Decision):
    review_confirmed: Literal[True]


def summaries(items: list[ChequeBookRequest]) -> list[AdminSummary]:
    return [AdminSummary(**AdminSummary.values(r)) for r in items]


@router.get("/dashboard")
def dashboard(session: Session = Depends(get_session)) -> Dashboard:
    return Dashboard(
        counts=Counts(**review.dashboard_counts(session)),
        recent=summaries(review.list_requests(session, review.Filters(), limit=6)),
    )


@router.get("/branches")
def branches(session: Session = Depends(get_session)) -> list[BranchOption]:
    return [BranchOption(code=b.branch_code, name=b.branch_name) for b in review.branches(session)]


@router.get("/requests")
def all_requests(
    search: Annotated[str | None, Query(max_length=20)] = None,
    branch: Annotated[str | None, Query(max_length=10)] = None,
    account_type: Literal["SB", "CA", "CC", "OD"] | None = None,
    status: RequestStatus | None = None,
    submitted_from: date | None = None,
    submitted_to: date | None = None,
    pending_review: bool = False,
    session: Session = Depends(get_session),
) -> list[AdminSummary]:
    filters = review.Filters(
        search, branch, account_type, status, submitted_from, submitted_to, pending_review
    )
    return summaries(review.list_requests(session, filters))


@router.get("/requests/{request_id}")
def detail(request_id: int, session: Session = Depends(get_session)) -> AdminDetail:
    try:
        return AdminDetail.of(session, review.get(session, request_id))
    except RequestNotFound:
        raise HTTPException(404, "Request not found") from None


def _act(session: Session, action) -> AdminDetail:
    try:
        return AdminDetail.of(session, action())
    except RequestNotFound:
        raise HTTPException(404, "Request not found") from None
    except RequestConflict as error:
        raise HTTPException(409, str(error)) from None
    except review.ReasonRequired as error:
        raise HTTPException(422, str(error)) from None


@router.post("/requests/{request_id}/start-review")
def start_review(
    request_id: int,
    request: Request,
    user: User = Depends(require_admin),
    session: Session = Depends(get_session),
) -> AdminDetail:
    return _act(
        session, lambda: review.start_review(session, user, request_id, origin_of(request))
    )


def _decide(
    decision: RequestStatus,
    request_id: int,
    body: Decision,
    request: Request,
    user: User,
    session: Session,
) -> AdminDetail:
    return _act(
        session,
        lambda: review.decide(
            session, user, request_id, body.version, decision, body.reason, origin_of(request)
        ),
    )


@router.post("/requests/{request_id}/approve")
def approve(
    request_id: int,
    body: Approval,
    request: Request,
    user: User = Depends(require_admin),
    session: Session = Depends(get_session),
) -> AdminDetail:
    return _decide(RequestStatus.APPROVED, request_id, body, request, user, session)


@router.post("/requests/{request_id}/return")
def return_to_branch(
    request_id: int,
    body: Decision,
    request: Request,
    user: User = Depends(require_admin),
    session: Session = Depends(get_session),
) -> AdminDetail:
    return _decide(RequestStatus.RETURNED, request_id, body, request, user, session)


@router.post("/requests/{request_id}/reject")
def reject(
    request_id: int,
    body: Decision,
    request: Request,
    user: User = Depends(require_admin),
    session: Session = Depends(get_session),
) -> AdminDetail:
    return _decide(RequestStatus.REJECTED, request_id, body, request, user, session)
