"""Serial allocation and sequence control.

`allocate` is not a route of its own. Print Once (`print_jobs.consume_authorization`) calls it
inside the transaction that also creates the print job and sets the print lock.
"""

from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.application import audit
from app.application.requests import BANK_TIMEZONE
from app.domain.requests import RequestStatus
from app.domain.serials import AllocationStatus, SequenceGroup, book_ranges, group_for
from app.infrastructure.models import (
    ChequeBookRequest,
    SerialAssignment,
    SerialSequenceControl,
    User,
)


class AllocationRefused(Exception):
    pass


class SequenceConflict(Exception):
    pass


def _locked(session: Session, group: SequenceGroup) -> SerialSequenceControl:
    """SELECT ... FOR UPDATE: anyone else wanting this sequence waits until we finish."""
    return session.scalars(
        select(SerialSequenceControl)
        .where(SerialSequenceControl.sequence_group == group)
        .with_for_update()
        # Use what is in the database now, not a copy read before the lock.
        .execution_options(populate_existing=True)
    ).one()


def allocate(
    session: Session, user: User, request_id: int, origin: audit.Origin
) -> list[SerialAssignment]:
    """Assign one range per book and advance the counter. The caller commits or rolls back."""
    # The request is locked first, then the sequence, so one request cannot be allocated twice.
    request = session.scalars(
        select(ChequeBookRequest)
        .where(ChequeBookRequest.id == request_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).one_or_none()
    if request is None:
        raise AllocationRefused("Request not found")
    if request.status != RequestStatus.PRINT_READY:
        raise AllocationRefused("Only a print-ready request can be given serials")
    if session.scalar(
        select(SerialAssignment.id).where(SerialAssignment.request_id == request.id).limit(1)
    ):
        raise AllocationRefused("Serials have already been assigned to this request")

    group = group_for(request.account_type)
    control = _locked(session, group)
    if not control.active:
        raise AllocationRefused(f"The {group} sequence is paused")

    before = control.next_serial
    year = datetime.now(UTC).astimezone(BANK_TIMEZONE).year
    rows = []
    ranges = book_ranges(control.next_serial, request.book_count, request.leaves_per_book)
    for book, (start, end) in enumerate(ranges, start=1):
        number = session.scalar(select(func.nextval("assignment_no_seq")))
        row = SerialAssignment(
            assignment_no=f"SA-{year}-{number:06d}",
            request_id=request.id,
            book_sequence=book,
            branch_id=request.branch_id,
            account_reference=request.account_no_hash,
            masked_account_no=f"••••••{request.account_last4}",
            account_type=request.account_type,
            sequence_group=group,
            serial_start=start,
            serial_end=end,
            leaves_count=request.leaves_per_book,
            allocated_by=user.id,
            allocation_status=AllocationStatus.ALLOCATED,
        )
        session.add(row)
        rows.append(row)

    control.last_allocated_serial = rows[-1].serial_end
    control.next_serial = rows[-1].serial_end + 1
    control.version += 1
    control.updated_by = user.id
    control.updated_at = func.now()
    audit.record(
        session,
        "SERIALS_ALLOCATED",
        actor_id=user.id,
        entity_type="CHEQUE_BOOK_REQUEST",
        entity_id=request.request_no,
        before={"sequence_group": group, "next_serial": before},
        after={
            "sequence_group": group,
            "next_serial": control.next_serial,
            "ranges": [[row.serial_start, row.serial_end] for row in rows],
        },
        origin=origin,
    )
    session.flush()
    return rows


def sequences(session: Session) -> list[SerialSequenceControl]:
    rows = {row.sequence_group: row for row in session.scalars(select(SerialSequenceControl))}
    return [rows[group] for group in SequenceGroup]


def set_active(
    session: Session,
    user: User,
    group: SequenceGroup,
    active: bool,
    version: int,
    reason: str,
    origin: audit.Origin,
) -> SerialSequenceControl:
    """Pause or resume. Numbers are never changed here (decision D7)."""
    control = _locked(session, group)
    if control.version != version:
        raise SequenceConflict("This sequence has changed. Reload it and try again")
    if control.active == active:
        raise SequenceConflict(f"The sequence is already {'active' if active else 'paused'}")
    control.active = active
    control.version += 1
    control.updated_by = user.id
    control.updated_at = func.now()
    audit.record(
        session,
        "SERIAL_SEQUENCE_RESUMED" if active else "SERIAL_SEQUENCE_PAUSED",
        actor_id=user.id,
        entity_type="SERIAL_SEQUENCE",
        entity_id=group,
        reason=reason,
        before={"active": not active},
        after={"active": active},
        origin=origin,
    )
    session.commit()
    return control


def allocation_history(session: Session) -> list[SerialAssignment]:
    return list(
        session.scalars(
            select(SerialAssignment).order_by(
                SerialAssignment.allocated_at.desc(), SerialAssignment.id.desc()
            )
        )
    )
