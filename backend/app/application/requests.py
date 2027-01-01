"""Branch side of the request workflow. Every function is limited to one branch."""

from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.application import audit
from app.domain.requests import CLOSED, DASHBOARD_GROUPS, TRANSITIONS, RequestStatus
from app.infrastructure import account_crypto
from app.infrastructure.models import ChequeBookProduct, ChequeBookRequest, RequestHistory, User

BANK_TIMEZONE = ZoneInfo("Asia/Kolkata")


class RequestNotFound(Exception):
    pass


class RequestConflict(Exception):
    pass


class InvalidRequest(Exception):
    pass


@dataclass(frozen=True)
class RequestDetails:
    """What a branch user may enter. Branch, number and status are never taken from the client."""

    customer_name: str
    account_type: str
    book_count: int
    leaves_per_book: int
    remarks: str | None
    authorization_reference: str | None


def active_products(session: Session) -> list[ChequeBookProduct]:
    return list(
        session.scalars(
            select(ChequeBookProduct)
            .where(ChequeBookProduct.active)
            .order_by(ChequeBookProduct.id)
        )
    )


def _check_product(session: Session, details: RequestDetails) -> None:
    available = session.scalar(
        select(ChequeBookProduct.id).where(
            ChequeBookProduct.product_code == details.account_type,
            ChequeBookProduct.leaves_count == details.leaves_per_book,
            ChequeBookProduct.active,
        )
    )
    if available is None:
        raise InvalidRequest("That cheque book product is not available")


def _set_account(request: ChequeBookRequest, account_no: str) -> None:
    request.encrypted_account_no = account_crypto.encrypt(account_no)
    request.account_no_hash = account_crypto.fingerprint(account_no)
    request.account_last4 = account_no[-4:]


def transition(
    session: Session,
    request: ChequeBookRequest,
    to_status: RequestStatus,
    user: User,
    origin: audit.Origin,
    reason: str | None = None,
) -> None:
    """The only way a status changes: checked against the allowed moves and recorded."""
    if to_status not in TRANSITIONS.get(request.status, ()):
        raise RequestConflict(f"A {request.status} request cannot become {to_status}")
    session.add(
        RequestHistory(
            request_id=request.id,
            from_status=request.status,
            to_status=to_status,
            actor_id=user.id,
            reason=reason,
            correlation_id=origin.correlation_id,
        )
    )
    request.status = to_status


def submit(
    session: Session,
    user: User,
    details: RequestDetails,
    account_no: str,
    origin: audit.Origin,
) -> ChequeBookRequest:
    """Create and submit in one step. No serial numbers are involved."""
    _check_product(session, details)
    now = datetime.now(UTC)
    number = session.scalar(select(func.nextval("request_no_seq")))
    request = ChequeBookRequest(
        request_no=f"CBR-{now.astimezone(BANK_TIMEZONE).year}-{number:06d}",
        branch_id=user.branch_id,
        created_by=user.id,
        authorization_verified=True,
        cbs_checked_at=now,
        submitted_at=now,
        status=RequestStatus.SUBMITTED,
        **asdict(details),
    )
    _set_account(request, account_no)
    session.add(request)
    session.flush()
    session.add(
        RequestHistory(
            request_id=request.id,
            to_status=RequestStatus.SUBMITTED,
            actor_id=user.id,
            correlation_id=origin.correlation_id,
        )
    )
    audit.record(
        session,
        "REQUEST_SUBMITTED",
        actor_id=user.id,
        entity_type="CHEQUE_BOOK_REQUEST",
        entity_id=request.request_no,
        after=asdict(details) | {"account_last4": request.account_last4},
        origin=origin,
    )
    session.commit()
    return request


def get_own(
    session: Session, user: User, request_id: int, origin: audit.Origin, *, lock: bool = False
) -> ChequeBookRequest:
    query = select(ChequeBookRequest).where(ChequeBookRequest.id == request_id)
    if lock:
        query = query.with_for_update()
    request = session.scalar(query)
    if request is None or request.branch_id != user.branch_id:
        if request is not None:
            audit.record(
                session,
                "ACCESS_DENIED",
                actor_id=user.id,
                entity_type="CHEQUE_BOOK_REQUEST",
                entity_id=request.request_no,
                reason="request belongs to another branch",
                origin=origin,
            )
            session.commit()
        # Same answer either way, so ids of other branches are not confirmed.
        raise RequestNotFound
    return request


def resubmit(
    session: Session,
    user: User,
    request_id: int,
    version: int,
    details: RequestDetails,
    account_no: str | None,
    origin: audit.Origin,
) -> ChequeBookRequest:
    """Correct a returned request. A blank account number keeps the stored one."""
    _check_product(session, details)
    request = get_own(session, user, request_id, origin, lock=True)
    if request.status != RequestStatus.RETURNED:
        raise RequestConflict("Only a returned request can be corrected")
    if request.version != version:
        raise RequestConflict("This request has changed. Reload it and try again")

    before = {name: getattr(request, name) for name in asdict(details)}
    before["account_last4"] = request.account_last4
    for name, value in asdict(details).items():
        setattr(request, name, value)
    if account_no:
        _set_account(request, account_no)
    request.version += 1
    request.cbs_checked_at = datetime.now(UTC)
    transition(session, request, RequestStatus.RESUBMITTED, user, origin)
    audit.record(
        session,
        "REQUEST_RESUBMITTED",
        actor_id=user.id,
        entity_type="CHEQUE_BOOK_REQUEST",
        entity_id=request.request_no,
        before=before,
        after=asdict(details) | {"account_last4": request.account_last4},
        origin=origin,
    )
    session.commit()
    return request


def list_for_branch(
    session: Session, branch_id: int, limit: int | None = None
) -> list[ChequeBookRequest]:
    query = (
        select(ChequeBookRequest)
        .where(ChequeBookRequest.branch_id == branch_id)
        .order_by(ChequeBookRequest.submitted_at.desc(), ChequeBookRequest.id.desc())
        .limit(limit)
    )
    return list(session.scalars(query))


def dashboard_counts(session: Session, branch_id: int) -> dict[str, int]:
    by_status = dict(
        session.execute(
            select(ChequeBookRequest.status, func.count())
            .where(ChequeBookRequest.branch_id == branch_id)
            .group_by(ChequeBookRequest.status)
        ).all()
    )
    counts = {
        card: sum(by_status.get(status, 0) for status in statuses)
        for card, statuses in DASHBOARD_GROUPS.items()
    }
    return {"total": sum(by_status.values())} | counts


def has_open_duplicate(session: Session, request: ChequeBookRequest) -> bool:
    """Same account and type, still open, within the same branch."""
    return (
        session.scalar(
            select(ChequeBookRequest.id)
            .where(
                ChequeBookRequest.id != request.id,
                ChequeBookRequest.branch_id == request.branch_id,
                ChequeBookRequest.account_no_hash == request.account_no_hash,
                ChequeBookRequest.account_type == request.account_type,
                ChequeBookRequest.status.not_in(CLOSED),
            )
            .limit(1)
        )
        is not None
    )
