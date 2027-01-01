"""Global Serial Control. Admin only. No route here allocates, adjusts or resets a serial."""

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy.orm import Session

from app.api import free_text
from app.api.deps import origin_of, require_admin
from app.application import serials
from app.domain.serials import GROUP_ACCOUNT_TYPES, SequenceGroup
from app.infrastructure.database import get_session
from app.infrastructure.models import SerialAssignment, SerialSequenceControl, User

router = APIRouter(
    prefix="/admin/serial-sequences", tags=["serials"], dependencies=[Depends(require_admin)]
)


class Sequence(BaseModel):
    group: SequenceGroup
    account_types: list[str]
    last_allocated_serial: int
    next_serial: int
    active: bool
    version: int
    updated_by: str | None
    updated_at: datetime

    @classmethod
    def of(cls, c: SerialSequenceControl) -> "Sequence":
        group = SequenceGroup(c.sequence_group)
        return cls(
            group=group,
            account_types=list(GROUP_ACCOUNT_TYPES[group]),
            last_allocated_serial=c.last_allocated_serial,
            next_serial=c.next_serial,
            active=c.active,
            version=c.version,
            updated_by=c.updated_by_user.full_name if c.updated_by_user else None,
            updated_at=c.updated_at,
        )


class Allocation(BaseModel):
    assignment_no: str
    request_no: str
    book_sequence: int
    branch_code: str
    masked_account_no: str
    account_type: str
    sequence_group: str
    serial_start: int
    serial_end: int
    leaves_count: int
    allocated_by: str
    allocated_at: datetime
    allocation_status: str

    @classmethod
    def of(cls, a: SerialAssignment) -> "Allocation":
        return cls(
            request_no=a.request.request_no,
            branch_code=a.branch.branch_code,
            allocated_by=a.allocated_by_user.full_name,
            **{
                name: getattr(a, name)
                for name in (
                    "assignment_no",
                    "book_sequence",
                    "masked_account_no",
                    "account_type",
                    "sequence_group",
                    "serial_start",
                    "serial_end",
                    "leaves_count",
                    "allocated_at",
                    "allocation_status",
                )
            },
        )


class Change(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: int
    reason: str = Field(max_length=500)

    @field_validator("reason")
    @classmethod
    def not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("A reason is required")
        return value.strip()
    no_account = field_validator("reason")(free_text.check)


@router.get("")
def list_sequences(session: Session = Depends(get_session)) -> list[Sequence]:
    return [Sequence.of(c) for c in serials.sequences(session)]


@router.get("/allocations")
def allocations(session: Session = Depends(get_session)) -> list[Allocation]:
    return [Allocation.of(a) for a in serials.allocation_history(session)]


def _set_active(
    group: SequenceGroup,
    active: bool,
    body: Change,
    request: Request,
    user: User,
    session: Session,
) -> Sequence:
    try:
        control = serials.set_active(
            session, user, group, active, body.version, body.reason, origin_of(request)
        )
    except serials.SequenceConflict as error:
        raise HTTPException(409, str(error)) from None
    return Sequence.of(control)


@router.post("/{group}/pause")
def pause(
    group: SequenceGroup,
    body: Change,
    request: Request,
    user: User = Depends(require_admin),
    session: Session = Depends(get_session),
) -> Sequence:
    return _set_active(group, False, body, request, user, session)


@router.post("/{group}/resume")
def resume(
    group: SequenceGroup,
    body: Change,
    request: Request,
    user: User = Depends(require_admin),
    session: Session = Depends(get_session),
) -> Sequence:
    return _set_active(group, True, body, request, user, session)
