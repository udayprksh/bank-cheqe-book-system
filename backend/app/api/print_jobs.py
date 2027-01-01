"""Printing and what follows it. Admin only.

Serials are assigned once. The output may be released again until Pass or Cancel closes the job.
No route gives serials back or reopens a closed job.
"""

from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy.orm import Session

from app.api import free_text
from app.api.deps import origin_of, require_admin
from app.api.printing import Sheet
from app.application import print_jobs, serials
from app.application.requests import RequestConflict, RequestNotFound
from app.domain.printing import VERIFICATION_CHECKLIST
from app.infrastructure.database import get_session
from app.infrastructure.models import PrintJob, User

router = APIRouter(prefix="/admin", tags=["print jobs"], dependencies=[Depends(require_admin)])


class Book(BaseModel):
    book_sequence: int
    assignment_no: str
    serial_start: int
    serial_end: int
    status: str


class Verification(BaseModel):
    outcome: str
    verified_by: str
    verified_at: datetime
    comments: str | None


class Job(BaseModel):
    request_id: int
    request_no: str
    version: int
    status: str
    job_number: str
    branch_code: str
    branch_name: str
    customer_name: str
    masked_account_no: str
    account_type: str
    sequence_group: str
    leaves_per_book: int
    physical_sheet_count: int
    books: list[Book]
    print_locked: bool
    authorized_by: str
    authorized_at: datetime
    output_released_at: datetime | None
    print_count: int
    outcome: str | None
    cancel_reason: str | None
    closed_by: str | None
    closed_at: datetime | None
    verification: Verification | None

    @classmethod
    def of(cls, job: PrintJob) -> "Job":
        r = job.request
        v = job.verification
        return cls(
            request_id=r.id,
            request_no=r.request_no,
            version=r.version,
            status=r.status,
            job_number=job.job_number,
            branch_code=r.branch.branch_code,
            branch_name=r.branch.branch_name,
            customer_name=job.customer_name_snapshot,
            masked_account_no=f"••••••{r.account_last4}",
            account_type=r.account_type,
            sequence_group=job.books[0].assignment.sequence_group,
            leaves_per_book=job.leaves_per_book,
            physical_sheet_count=job.physical_sheet_count,
            books=[
                Book(
                    book_sequence=b.assignment.book_sequence,
                    assignment_no=b.assignment.assignment_no,
                    serial_start=b.assignment.serial_start,
                    serial_end=b.assignment.serial_end,
                    status=b.book_status,
                )
                for b in job.books
            ],
            print_locked=job.print_locked,
            authorized_by=job.authorized_by_user.full_name,
            authorized_at=job.authorization_consumed_at,
            output_released_at=job.output_released_at,
            print_count=job.print_attempt_count if job.output_released_at else 0,
            outcome=job.outcome,
            cancel_reason=job.outcome_remarks,
            closed_by=job.printed_by_user.full_name if job.printed_by_user else None,
            closed_at=job.outcome_recorded_at,
            verification=Verification(
                outcome=v.outcome,
                verified_by=v.verified_by_user.full_name,
                verified_at=v.verified_at,
                comments=v.comments,
            )
            if v
            else None,
        )


class Output(BaseModel):
    job_number: str
    test_only: bool
    books: list[list[Sheet]]


class Versioned(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: int


class Authorization(Versioned):
    confirmed: Literal[True]


def _trimmed(value: str | None) -> str | None:
    return (value or "").strip() or None


class Check(Versioned):
    checklist: dict[str, bool]
    comments: str | None = Field(default=None, max_length=500)

    trimmed = field_validator("comments")(_trimmed)
    no_account = field_validator("comments")(free_text.check)


class Cancellation(Versioned):
    reason: str = Field(max_length=500)

    @field_validator("reason")
    @classmethod
    def required(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("A reason is required")
        return value.strip()

    no_account = field_validator("reason")(free_text.check)


def _run(action):
    try:
        return action()
    except RequestNotFound:
        raise HTTPException(404, "Request not found") from None
    except (RequestConflict, print_jobs.PrintRefused, serials.AllocationRefused) as error:
        raise HTTPException(409, str(error)) from None
    except print_jobs.InvalidOutcome as error:
        raise HTTPException(422, str(error)) from None


@router.get("/print-jobs")
def list_jobs(session: Session = Depends(get_session)) -> list[Job]:
    return [Job.of(job) for job in print_jobs.jobs(session)]


@router.get("/print-jobs/checklist")
def checklist() -> dict[str, str]:
    return VERIFICATION_CHECKLIST


@router.get("/print-jobs/{request_id}")
def job(request_id: int, session: Session = Depends(get_session)) -> Job:
    found = print_jobs.find(session, request_id)
    if found is None:
        raise HTTPException(404, "There is no print job for this request")
    return Job.of(found)


@router.post("/requests/{request_id}/consume-print-authorization")
def consume(
    request_id: int,
    body: Authorization,
    request: Request,
    user: User = Depends(require_admin),
    session: Session = Depends(get_session),
) -> Job:
    return _run(
        lambda: Job.of(
            print_jobs.consume_authorization(
                session, user, request_id, body.version, origin_of(request)
            )
        )
    )


# POST, not GET: it changes state, so it carries the CSRF header and is never cached or repeated.
@router.post("/requests/{request_id}/print-output")
def print_output(
    request_id: int,
    body: Versioned,
    request: Request,
    response: Response,
    user: User = Depends(require_admin),
    session: Session = Depends(get_session),
) -> Output:
    released = _run(
        lambda: print_jobs.release_output(
            session, user, request_id, body.version, origin_of(request)
        )
    )
    response.headers["Cache-Control"] = "no-store"
    return Output(
        job_number=released.job.job_number,
        # Production output is disabled, so anything released is a test print.
        test_only=True,
        books=[[Sheet.model_validate(s, from_attributes=True) for s in b] for b in released.books],
    )


@router.post("/requests/{request_id}/verify-print")
def verify_print(
    request_id: int,
    body: Check,
    request: Request,
    user: User = Depends(require_admin),
    session: Session = Depends(get_session),
) -> Job:
    """Pass: the only way a job ends well."""
    return _run(
        lambda: Job.of(
            print_jobs.pass_print(
                session,
                user,
                request_id,
                body.version,
                body.checklist,
                body.comments,
                origin_of(request),
            )
        )
    )


@router.post("/requests/{request_id}/cancel-print")
def cancel_print(
    request_id: int,
    body: Cancellation,
    request: Request,
    user: User = Depends(require_admin),
    session: Session = Depends(get_session),
) -> Job:
    return _run(
        lambda: Job.of(
            print_jobs.cancel_print(
                session, user, request_id, body.version, body.reason, origin_of(request)
            )
        )
    )
