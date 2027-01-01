"""Head Office side of the workflow. Sees every branch. Nothing here allocates serials."""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.application import audit
from app.application.requests import BANK_TIMEZONE, RequestConflict, RequestNotFound, transition
from app.domain.requests import ADMIN_DASHBOARD_GROUPS, CLOSED, PENDING_REVIEW, RequestStatus
from app.infrastructure.models import Branch, ChequeBookRequest, User

Request = ChequeBookRequest


class ReasonRequired(Exception):
    pass


@dataclass(frozen=True)
class Filters:
    search: str | None = None
    branch_code: str | None = None
    account_type: str | None = None
    status: RequestStatus | None = None
    submitted_from: date | None = None
    submitted_to: date | None = None
    pending_review: bool = False


def _start_of(day: date) -> datetime:
    return datetime.combine(day, time.min, BANK_TIMEZONE)


def list_requests(session: Session, filters: Filters, limit: int | None = None) -> list[Request]:
    query = select(Request).join(Branch)
    if filters.search:
        # autoescape: % and _ typed by the user are matched literally.
        query = query.where(Request.request_no.icontains(filters.search.strip(), autoescape=True))
    if filters.branch_code:
        query = query.where(Branch.branch_code == filters.branch_code)
    if filters.account_type:
        query = query.where(Request.account_type == filters.account_type)
    if filters.status:
        query = query.where(Request.status == filters.status)
    if filters.submitted_from:
        query = query.where(Request.submitted_at >= _start_of(filters.submitted_from))
    if filters.submitted_to:
        query = query.where(
            Request.submitted_at < _start_of(filters.submitted_to + timedelta(days=1))
        )
    if filters.pending_review:
        # Review queue: oldest first.
        query = query.where(Request.status.in_(PENDING_REVIEW))
        query = query.order_by(Request.submitted_at, Request.id)
    else:
        query = query.order_by(Request.submitted_at.desc(), Request.id.desc())
    return list(session.scalars(query.limit(limit)))


def dashboard_counts(session: Session) -> dict[str, int]:
    by_status = dict(
        session.execute(select(Request.status, func.count()).group_by(Request.status)).all()
    )
    return {
        card: sum(by_status.get(status, 0) for status in statuses)
        for card, statuses in ADMIN_DASHBOARD_GROUPS.items()
    }


def branches(session: Session) -> list[Branch]:
    return list(session.scalars(select(Branch).order_by(Branch.branch_code)))


def open_duplicates(session: Session, request: Request) -> list[Request]:
    """Other open requests for the same account and product, at any branch."""
    return list(
        session.scalars(
            select(Request)
            .where(
                Request.id != request.id,
                Request.account_no_hash == request.account_no_hash,
                Request.account_type == request.account_type,
                Request.status.not_in(CLOSED),
            )
            .order_by(Request.id)
        )
    )


def get(session: Session, request_id: int, *, lock: bool = False) -> Request:
    query = select(Request).where(Request.id == request_id)
    if lock:
        query = query.with_for_update()
    request = session.scalar(query)
    if request is None:
        raise RequestNotFound
    return request


def _audit(
    session: Session,
    event: str,
    request: Request,
    user: User,
    origin: audit.Origin,
    before: str,
    reason: str | None = None,
) -> None:
    audit.record(
        session,
        event,
        actor_id=user.id,
        entity_type="CHEQUE_BOOK_REQUEST",
        entity_id=request.request_no,
        reason=reason,
        before={"status": before},
        after={"status": request.status},
        origin=origin,
    )


def start_review(session: Session, user: User, request_id: int, origin: audit.Origin) -> Request:
    """Safe to repeat: a request already under review is left as it is."""
    request = get(session, request_id, lock=True)
    before = request.status
    if before != RequestStatus.UNDER_REVIEW:
        transition(session, request, RequestStatus.UNDER_REVIEW, user, origin)
        request.version += 1
        _audit(session, "REQUEST_REVIEW_STARTED", request, user, origin, before)
    session.commit()
    return request


EVENTS = {
    RequestStatus.APPROVED: "REQUEST_APPROVED",
    RequestStatus.RETURNED: "REQUEST_RETURNED",
    RequestStatus.REJECTED: "REQUEST_REJECTED",
}


def decide(
    session: Session,
    user: User,
    request_id: int,
    version: int,
    decision: RequestStatus,
    reason: str | None,
    origin: audit.Origin,
) -> Request:
    request = get(session, request_id, lock=True)
    if request.version != version:
        raise RequestConflict("This request has changed. Reload it and try again")
    if reason is None:
        if decision != RequestStatus.APPROVED:
            raise ReasonRequired("A reason is required")
        if open_duplicates(session, request):
            raise ReasonRequired("Give a reason for approving a possible duplicate")

    before = request.status
    transition(session, request, decision, user, origin, reason)
    if decision == RequestStatus.APPROVED:
        # Approval makes the request eligible for printing. Serials are assigned at Print Once.
        transition(session, request, RequestStatus.PRINT_READY, user, origin)
    request.version += 1
    _audit(session, EVENTS[decision], request, user, origin, before, reason)
    session.commit()
    return request
