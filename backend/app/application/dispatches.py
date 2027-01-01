"""Dispatch of verified books and receipt by the destination branch.

Serial ranges always come from the assignment ledger. Nobody types them.
"""

import hashlib
import json
from datetime import UTC, date, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.application import audit, printing
from app.application.requests import BANK_TIMEZONE, transition
from app.domain.dispatch import DispatchMode, DispatchStatus
from app.domain.printing import BookStatus
from app.domain.requests import RequestStatus
from app.domain.serials import AllocationStatus
from app.infrastructure.models import (
    ChequeBook,
    ChequeBookRequest,
    Dispatch,
    DispatchItem,
    DispatchSlip,
    User,
)


class DispatchNotFound(Exception):
    pass


class DispatchRefused(Exception):
    """The action is not allowed in the current state."""


def available_books(session: Session) -> list[ChequeBook]:
    """Verified books that are in no dispatch yet."""
    return list(
        session.scalars(
            select(ChequeBook)
            .join(ChequeBookRequest, ChequeBook.request_id == ChequeBookRequest.id)
            .where(
                ChequeBook.book_status == BookStatus.VERIFIED,
                ChequeBook.dispatch_id.is_(None),
                ChequeBookRequest.status == RequestStatus.PRINT_VERIFIED_APPROVED,
            )
            .order_by(ChequeBookRequest.branch_id, ChequeBook.id)
        )
    )


def _newest_first(query):
    return query.order_by(Dispatch.created_at.desc(), Dispatch.id.desc())


def all_dispatches(session: Session) -> list[Dispatch]:
    return list(session.scalars(_newest_first(select(Dispatch))))


def for_branch(session: Session, branch_id: int) -> list[Dispatch]:
    """A branch sees a dispatch only once it has left Head Office."""
    query = select(Dispatch).where(
        Dispatch.branch_id == branch_id, Dispatch.status != DispatchStatus.PREPARED
    )
    return list(session.scalars(_newest_first(query)))


def get(session: Session, dispatch_id: int, *, lock: bool = False) -> Dispatch:
    query = select(Dispatch).where(Dispatch.id == dispatch_id)
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    dispatch = session.scalar(query)
    if dispatch is None:
        raise DispatchNotFound
    return dispatch


def _check_version(dispatch: Dispatch, version: int) -> None:
    if dispatch.version != version:
        raise DispatchRefused("This dispatch has changed. Reload it and try again")


def _audit(
    session: Session,
    event: str,
    dispatch: Dispatch,
    user: User,
    origin: audit.Origin,
    after: dict,
    reason: str | None = None,
) -> None:
    audit.record(
        session,
        event,
        actor_id=user.id,
        entity_type="DISPATCH",
        entity_id=dispatch.dispatch_no,
        reason=reason,
        after={
            "status": dispatch.status,
            "requests": sorted({item.assignment.request.request_no for item in dispatch.items}),
        }
        | after,
        origin=origin,
    )


def create(
    session: Session, user: User, request_ids: list[int], origin: audit.Origin
) -> Dispatch:
    """Every book of each chosen request, all for one branch (decisions D13 and D14)."""
    wanted = sorted(set(request_ids))
    # Locked in id order, so two Admins cannot dispatch the same books or deadlock.
    requests = list(
        session.scalars(
            select(ChequeBookRequest)
            .where(ChequeBookRequest.id.in_(wanted))
            .order_by(ChequeBookRequest.id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
    )
    if len(requests) != len(wanted):
        raise DispatchRefused("A selected request does not exist")
    books = list(
        session.scalars(
            select(ChequeBook)
            .where(ChequeBook.request_id.in_(wanted))
            .order_by(ChequeBook.request_id, ChequeBook.id)
            .execution_options(populate_existing=True)
        )
    )
    for request in requests:
        own = [b for b in books if b.request_id == request.id]
        if any(b.dispatch_id is not None for b in own):
            raise DispatchRefused(f"{request.request_no} is already in a dispatch")
        if request.status != RequestStatus.PRINT_VERIFIED_APPROVED or not (
            own and all(b.book_status == BookStatus.VERIFIED for b in own)
        ):
            raise DispatchRefused(f"{request.request_no} has not passed print verification")
    if len({r.branch_id for r in requests}) != 1:
        raise DispatchRefused("All books in one dispatch must be for the same branch")

    now = datetime.now(UTC)
    today = now.astimezone(BANK_TIMEZONE)
    number = session.scalar(select(func.nextval("dispatch_no_seq")))
    branch = requests[0].branch
    dispatch = Dispatch(
        dispatch_no=f"DSP-{today.year}-{number:06d}",
        slip_no=f"DS-{today.year}-{number:06d}",
        branch_id=branch.id,
        delivery_address_snapshot=list(printing.address_lines(branch)),
        status=DispatchStatus.PREPARED,
        version=1,
        mode=DispatchMode.COURIER,
        dispatch_date=today.date(),
        created_by=user.id,
        created_at=now,
    )
    session.add(dispatch)
    session.flush()
    for book in books:
        book.dispatch_id = dispatch.id
        session.add(
            DispatchItem(
                dispatch_id=dispatch.id,
                cheque_book_id=book.id,
                serial_assignment_id=book.serial_assignment_id,
                serial_start_snapshot=book.assignment.serial_start,
                serial_end_snapshot=book.assignment.serial_end,
            )
        )
    session.flush()
    _audit(session, "DISPATCH_PREPARED", dispatch, user, origin, {"books": len(books)})
    session.commit()
    return dispatch


def update(
    session: Session,
    user: User,
    dispatch_id: int,
    version: int,
    mode: DispatchMode,
    courier_name: str | None,
    tracking_no: str | None,
    dispatch_date: date,
    remarks: str | None,
    origin: audit.Origin,
) -> Dispatch:
    dispatch = get(session, dispatch_id, lock=True)
    _check_version(dispatch, version)
    if dispatch.status != DispatchStatus.PREPARED:
        raise DispatchRefused("This dispatch has already left Head Office")
    dispatch.mode = mode
    dispatch.courier_name = courier_name
    dispatch.tracking_no = tracking_no
    dispatch.dispatch_date = dispatch_date
    dispatch.remarks = remarks
    dispatch.version += 1
    details = {
        "mode": mode,
        "courier_name": courier_name,
        "tracking_no": tracking_no,
        "dispatch_date": dispatch_date.isoformat(),
    }
    _audit(session, "DISPATCH_DETAILS_UPDATED", dispatch, user, origin, details, remarks)
    session.commit()
    return dispatch


def _move(
    session: Session,
    dispatch: Dispatch,
    user: User,
    to_request: RequestStatus,
    allocation: AllocationStatus,
    book_status: BookStatus,
    origin: audit.Origin,
) -> None:
    """Carry the requests, books and ledger rows along with their dispatch."""
    requests = {item.book.request_id: item.assignment.request for item in dispatch.items}
    for request_id in sorted(requests):
        request = session.get(
            ChequeBookRequest, request_id, with_for_update=True, populate_existing=True
        )
        transition(session, request, to_request, user, origin)
        request.version += 1
    for item in dispatch.items:
        item.assignment.allocation_status = allocation
        item.book.book_status = book_status


def mark_dispatched(
    session: Session, user: User, dispatch_id: int, version: int, origin: audit.Origin
) -> Dispatch:
    dispatch = get(session, dispatch_id, lock=True)
    _check_version(dispatch, version)
    if dispatch.status != DispatchStatus.PREPARED:
        raise DispatchRefused("This dispatch has already left Head Office")
    # Before the status: loading the user must not flush a half-made handover.
    dispatch.dispatched_by = user.id
    dispatch.status = DispatchStatus.DISPATCHED
    dispatch.dispatched_at = datetime.now(UTC)
    dispatch.version += 1
    _move(
        session,
        dispatch,
        user,
        RequestStatus.DISPATCHED,
        AllocationStatus.DISPATCHED,
        BookStatus.DISPATCHED,
        origin,
    )
    _audit(session, "DISPATCHED", dispatch, user, origin, {"books": len(dispatch.items)})
    session.commit()
    return dispatch


def record_slip_print(
    session: Session, user: User, dispatch_id: int, content: dict, origin: audit.Origin
) -> DispatchSlip:
    """Log one copy. It touches no book, serial or print lock."""
    dispatch = get(session, dispatch_id, lock=True)
    copy = 1 + session.scalar(
        select(func.count()).select_from(DispatchSlip).where(
            DispatchSlip.dispatch_id == dispatch.id
        )
    )
    slip = DispatchSlip(
        dispatch_id=dispatch.id,
        copy_number=copy,
        duplicate_flag=copy > 1,
        printed_at=datetime.now(UTC),
        printed_by=user.id,
        content_hash=hashlib.sha256(json.dumps(content, sort_keys=True).encode()).hexdigest(),
    )
    session.add(slip)
    details = {"slip_no": dispatch.slip_no, "copy_number": copy}
    _audit(session, "DISPATCH_SLIP_PRINTED", dispatch, user, origin, details)
    session.commit()
    return slip


def _own_in_transit(
    session: Session, user: User, dispatch_id: int, version: int, origin: audit.Origin
) -> Dispatch:
    """The dispatch, only if it is on its way to the signed-in user's branch."""
    dispatch = session.scalar(
        select(Dispatch)
        .where(Dispatch.id == dispatch_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if dispatch is None or dispatch.branch_id != user.branch_id:
        if dispatch is not None:
            audit.record(
                session,
                "ACCESS_DENIED",
                actor_id=user.id,
                entity_type="DISPATCH",
                entity_id=dispatch.dispatch_no,
                reason="dispatch belongs to another branch",
                origin=origin,
            )
            session.commit()
        raise DispatchNotFound
    if dispatch.status == DispatchStatus.PREPARED:
        raise DispatchNotFound
    if dispatch.status == DispatchStatus.RECEIVED:
        raise DispatchRefused("Receipt is already confirmed")
    _check_version(dispatch, version)
    return dispatch


def confirm_receipt(
    session: Session,
    user: User,
    dispatch_id: int,
    version: int,
    remarks: str | None,
    origin: audit.Origin,
) -> Dispatch:
    dispatch = _own_in_transit(session, user, dispatch_id, version, origin)
    if dispatch.discrepancy_note and not remarks:
        raise DispatchRefused("Say in the remarks how the reported discrepancy was settled")
    now = datetime.now(UTC)
    dispatch.status = DispatchStatus.RECEIVED
    dispatch.received_by = user.id
    dispatch.received_at = now
    dispatch.receipt_remarks = remarks
    dispatch.version += 1
    _move(
        session,
        dispatch,
        user,
        RequestStatus.RECEIVED,
        AllocationStatus.RECEIVED,
        BookStatus.RECEIVED,
        origin,
    )
    for item in dispatch.items:
        item.book.received_at = now
    ranges = [[i.serial_start_snapshot, i.serial_end_snapshot] for i in dispatch.items]
    _audit(session, "RECEIPT_CONFIRMED", dispatch, user, origin, {"ranges": ranges}, remarks)
    session.commit()
    return dispatch


def report_discrepancy(
    session: Session,
    user: User,
    dispatch_id: int,
    version: int,
    note: str,
    origin: audit.Origin,
) -> Dispatch:
    """Recorded and held: the dispatch stays unreceived and nothing else changes (D15)."""
    dispatch = _own_in_transit(session, user, dispatch_id, version, origin)
    if dispatch.discrepancy_note:
        raise DispatchRefused("A discrepancy is already reported for this dispatch")
    dispatch.discrepancy_note = note
    dispatch.discrepancy_reported_by = user.id
    dispatch.discrepancy_reported_at = datetime.now(UTC)
    dispatch.version += 1
    _audit(session, "DISPATCH_DISCREPANCY_REPORTED", dispatch, user, origin, {}, note)
    session.commit()
    return dispatch
