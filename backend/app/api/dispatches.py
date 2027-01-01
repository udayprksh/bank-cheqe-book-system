"""Dispatch for Head Office, and receipt for the destination branch."""

from datetime import date, datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy.orm import Session

from app.api import free_text
from app.api.deps import branch_scope, origin_of, require_admin, require_branch_user
from app.application import dispatches
from app.application.requests import RequestConflict
from app.domain.dispatch import DispatchMode
from app.infrastructure.database import get_session
from app.infrastructure.models import ChequeBook, Dispatch, User

admin_router = APIRouter(
    prefix="/admin/dispatches", tags=["dispatch"], dependencies=[Depends(require_admin)]
)
branch_router = APIRouter(prefix="/branch/dispatches", tags=["dispatch"])


class AvailableBook(BaseModel):
    request_id: int
    request_no: str
    branch_code: str
    branch_name: str
    customer_name: str
    account_type: str
    book_sequence: int
    serial_start: int
    serial_end: int

    @classmethod
    def of(cls, book: ChequeBook) -> "AvailableBook":
        row = book.assignment
        return cls(
            request_id=row.request_id,
            request_no=row.request.request_no,
            branch_code=row.branch.branch_code,
            branch_name=row.branch.branch_name,
            customer_name=row.request.customer_name,
            account_type=row.account_type,
            book_sequence=row.book_sequence,
            serial_start=row.serial_start,
            serial_end=row.serial_end,
        )


class Item(BaseModel):
    request_no: str
    requested_at: datetime
    customer_name: str
    masked_account_no: str
    account_type: str
    sequence_group: str
    book_sequence: int
    leaves_count: int
    serial_start: int
    serial_end: int


class DispatchOut(BaseModel):
    id: int
    version: int
    dispatch_no: str
    slip_no: str
    status: str
    branch_code: str
    branch_name: str
    delivery_address: list[str]
    mode: str
    courier_name: str | None
    tracking_no: str | None
    dispatch_date: date
    remarks: str | None
    prepared_by: str
    prepared_at: datetime
    dispatched_by: str | None
    dispatched_at: datetime | None
    discrepancy_note: str | None
    discrepancy_reported_by: str | None
    discrepancy_reported_at: datetime | None
    received_by: str | None
    received_at: datetime | None
    receipt_remarks: str | None
    slip_copies: int
    items: list[Item]
    total_books: int
    total_leaves: int

    @classmethod
    def of(cls, d: Dispatch) -> "DispatchOut":
        def name(user: User | None) -> str | None:
            return user.full_name if user else None

        items = [
            Item(
                request_no=row.request.request_no,
                requested_at=row.request.submitted_at,
                customer_name=row.request.customer_name,
                masked_account_no=row.masked_account_no,
                account_type=row.account_type,
                sequence_group=row.sequence_group,
                book_sequence=row.book_sequence,
                leaves_count=row.leaves_count,
                serial_start=row.serial_start,
                serial_end=row.serial_end,
            )
            for row in (i.assignment for i in d.items)
        ]
        return cls(
            id=d.id,
            version=d.version,
            dispatch_no=d.dispatch_no,
            slip_no=d.slip_no,
            status=d.status,
            branch_code=d.branch.branch_code,
            branch_name=d.branch.branch_name,
            delivery_address=d.delivery_address_snapshot,
            mode=d.mode,
            courier_name=d.courier_name,
            tracking_no=d.tracking_no,
            dispatch_date=d.dispatch_date,
            remarks=d.remarks,
            prepared_by=d.created_by_user.full_name,
            prepared_at=d.created_at,
            dispatched_by=name(d.dispatched_by_user),
            dispatched_at=d.dispatched_at,
            discrepancy_note=d.discrepancy_note,
            discrepancy_reported_by=name(d.discrepancy_user),
            discrepancy_reported_at=d.discrepancy_reported_at,
            received_by=name(d.received_by_user),
            received_at=d.received_at,
            receipt_remarks=d.receipt_remarks,
            slip_copies=len(d.slips),
            items=items,
            total_books=len(items),
            total_leaves=sum(i.leaves_count for i in items),
        )


class SlipCopy(BaseModel):
    copy_number: int
    duplicate: bool
    printed_at: datetime
    printed_by: str


class Body(BaseModel):
    # Serial values and branches are never accepted: unknown fields are refused.
    model_config = ConfigDict(extra="forbid")


def _trimmed(value: str | None) -> str | None:
    return (value or "").strip() or None


class NewDispatch(Body):
    request_ids: list[int] = Field(min_length=1, max_length=100)


class Versioned(Body):
    version: int


class Details(Versioned):
    mode: DispatchMode
    courier_name: str | None = Field(default=None, max_length=100)
    tracking_no: str | None = Field(default=None, max_length=100)
    dispatch_date: date
    remarks: str | None = Field(default=None, max_length=500)

    trimmed = field_validator("courier_name", "tracking_no", "remarks")(_trimmed)
    no_account = field_validator("courier_name", "remarks")(free_text.check)


class Handover(Versioned):
    confirmed: Literal[True]


class Receipt(Versioned):
    confirmed: Literal[True]
    remarks: str | None = Field(default=None, max_length=500)

    trimmed = field_validator("remarks")(_trimmed)
    no_account = field_validator("remarks")(free_text.check)


class Discrepancy(Versioned):
    note: str = Field(max_length=500)

    @field_validator("note")
    @classmethod
    def required(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Describe the discrepancy")
        return value.strip()

    no_account = field_validator("note")(free_text.check)


def _run(action):
    try:
        return action()
    except dispatches.DispatchNotFound:
        raise HTTPException(404, "Dispatch not found") from None
    except (dispatches.DispatchRefused, RequestConflict) as error:
        raise HTTPException(409, str(error)) from None


@admin_router.get("")
def list_all(session: Session = Depends(get_session)) -> list[DispatchOut]:
    return [DispatchOut.of(d) for d in dispatches.all_dispatches(session)]


@admin_router.get("/available")
def available(session: Session = Depends(get_session)) -> list[AvailableBook]:
    return [AvailableBook.of(b) for b in dispatches.available_books(session)]


@admin_router.post("", status_code=201)
def create(
    body: NewDispatch,
    request: Request,
    user: User = Depends(require_admin),
    session: Session = Depends(get_session),
) -> DispatchOut:
    return _run(
        lambda: DispatchOut.of(
            dispatches.create(session, user, body.request_ids, origin_of(request))
        )
    )


@admin_router.put("/{dispatch_id}")
def update(
    dispatch_id: int,
    body: Details,
    request: Request,
    user: User = Depends(require_admin),
    session: Session = Depends(get_session),
) -> DispatchOut:
    return _run(
        lambda: DispatchOut.of(
            dispatches.update(
                session,
                user,
                dispatch_id,
                body.version,
                body.mode,
                body.courier_name,
                body.tracking_no,
                body.dispatch_date,
                body.remarks,
                origin_of(request),
            )
        )
    )


@admin_router.post("/{dispatch_id}/mark-dispatched")
def mark_dispatched(
    dispatch_id: int,
    body: Handover,
    request: Request,
    user: User = Depends(require_admin),
    session: Session = Depends(get_session),
) -> DispatchOut:
    return _run(
        lambda: DispatchOut.of(
            dispatches.mark_dispatched(
                session, user, dispatch_id, body.version, origin_of(request)
            )
        )
    )


@admin_router.get("/{dispatch_id}/dispatch-slip")
def slip(dispatch_id: int, session: Session = Depends(get_session)) -> DispatchOut:
    return _run(lambda: DispatchOut.of(dispatches.get(session, dispatch_id)))


@admin_router.post("/{dispatch_id}/dispatch-slip/print-record")
def print_record(
    dispatch_id: int,
    request: Request,
    user: User = Depends(require_admin),
    session: Session = Depends(get_session),
) -> SlipCopy:
    def record():
        shown = DispatchOut.of(dispatches.get(session, dispatch_id))
        content = shown.model_dump(mode="json", exclude={"slip_copies"})
        row = dispatches.record_slip_print(
            session, user, dispatch_id, content, origin_of(request)
        )
        return SlipCopy(
            copy_number=row.copy_number,
            duplicate=row.duplicate_flag,
            printed_at=row.printed_at,
            printed_by=user.full_name,
        )

    return _run(record)


@branch_router.get("")
def list_own(
    branch_id: int = Depends(branch_scope), session: Session = Depends(get_session)
) -> list[DispatchOut]:
    return [DispatchOut.of(d) for d in dispatches.for_branch(session, branch_id)]


@branch_router.post("/{dispatch_id}/confirm-receipt")
def confirm_receipt(
    dispatch_id: int,
    body: Receipt,
    request: Request,
    user: User = Depends(require_branch_user),
    session: Session = Depends(get_session),
) -> DispatchOut:
    return _run(
        lambda: DispatchOut.of(
            dispatches.confirm_receipt(
                session, user, dispatch_id, body.version, body.remarks, origin_of(request)
            )
        )
    )


@branch_router.post("/{dispatch_id}/report-discrepancy")
def report_discrepancy(
    dispatch_id: int,
    body: Discrepancy,
    request: Request,
    user: User = Depends(require_branch_user),
    session: Session = Depends(get_session),
) -> DispatchOut:
    return _run(
        lambda: DispatchOut.of(
            dispatches.report_discrepancy(
                session, user, dispatch_id, body.version, body.note, origin_of(request)
            )
        )
    )
