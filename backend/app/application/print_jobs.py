"""Serial assignment at the first print, printing and reprinting, then Pass or Cancel.

A job keeps its serials and may be printed again until Pass or Cancel sets its outcome. After that
the database refuses any change. Nothing assigns serials a second time or gives them back.
"""

import hashlib
import json
from dataclasses import asdict, dataclass
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.application import audit, printing, serials
from app.application.requests import BANK_TIMEZONE, RequestConflict, RequestNotFound, transition
from app.config import get_settings
from app.domain.printing import (
    PRODUCTION_OUTPUT_ENABLED,
    VERIFICATION_CHECKLIST,
    BookStatus,
    PrintOutcome,
    PrintSnapshot,
    Sheet,
    book_sheets,
)
from app.domain.requests import RequestStatus
from app.domain.serials import AllocationStatus
from app.infrastructure import account_crypto
from app.infrastructure.models import (
    ChequeBook,
    ChequeBookRequest,
    PrintJob,
    PrintVerification,
    User,
)


class PrintRefused(Exception):
    """The action is not allowed in the current state."""


class InvalidOutcome(Exception):
    pass


def print_once_blocker(request: ChequeBookRequest) -> str | None:
    """Why the authorization may not be consumed now, so that nothing is used up in vain."""
    # Production output is off, so outside development nothing may be consumed.
    if get_settings().app_env == "production" and not PRODUCTION_OUTPUT_ENABLED:
        return "Production printing is disabled"
    # From Branch Master only. It is never derived from the IFSC or typed at printing.
    if not (request.branch.micr_code or "").strip():
        return "The branch has no MICR code in Branch Master"
    return None


def _locked_request(session: Session, request_id: int) -> ChequeBookRequest:
    request = session.scalars(
        select(ChequeBookRequest)
        .where(ChequeBookRequest.id == request_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).one_or_none()
    if request is None:
        raise RequestNotFound
    return request


def find(session: Session, request_id: int) -> PrintJob | None:
    return session.scalar(
        select(PrintJob)
        .where(PrintJob.request_id == request_id)
        .execution_options(populate_existing=True)
    )


def jobs(session: Session) -> list[PrintJob]:
    return list(
        session.scalars(
            select(PrintJob).order_by(PrintJob.authorization_consumed_at.desc(), PrintJob.id.desc())
        )
    )


def _locked_job(
    session: Session, request_id: int, version: int
) -> tuple[ChequeBookRequest, PrintJob]:
    request = _locked_request(session, request_id)
    job = find(session, request_id)
    if job is None:
        raise PrintRefused("This request has not been printed yet")
    if request.version != version:
        raise RequestConflict("This request has changed. Reload it and try again")
    return request, job


def _audit(
    session: Session,
    event: str,
    request: ChequeBookRequest,
    job: PrintJob,
    user: User,
    origin: audit.Origin,
    after: dict,
    reason: str | None = None,
) -> None:
    audit.record(
        session,
        event,
        actor_id=user.id,
        entity_type="PRINT_JOB",
        entity_id=job.job_number,
        reason=reason,
        after={"request_no": request.request_no, "status": request.status} | after,
        origin=origin,
    )


def _snapshot(job: PrintJob) -> PrintSnapshot:
    return PrintSnapshot(
        template_code=job.template.template_code,
        template_version=job.template_version,
        branch_address=tuple(job.branch_address_snapshot),
        micr_code=job.branch_micr_code_snapshot,
        account_code=job.account_code_snapshot,
        transaction_code=job.transaction_code_snapshot,
        customer_name=job.customer_name_snapshot,
        leaves_per_book=job.leaves_per_book,
        books=tuple(
            tuple(str(n) for n in range(book["serial_start"], book["serial_end"] + 1))
            for book in job.serial_assignment_snapshot
        ),
    )


def _record_refusal(
    session: Session, user: User, request_id: int, reason: str, origin: audit.Origin
) -> None:
    """Repeated clicks and failed allocations are kept, although nothing else was changed."""
    request = session.get(ChequeBookRequest, request_id)
    audit.record(
        session,
        "PRINT_ONCE_REFUSED",
        actor_id=user.id,
        entity_type="CHEQUE_BOOK_REQUEST",
        entity_id=request.request_no,
        reason=reason[:500],
        origin=origin,
    )
    session.commit()


def consume_authorization(
    session: Session, user: User, request_id: int, version: int, origin: audit.Origin
) -> PrintJob:
    """Print Once. Serials, ledger, job and lock are committed together or not at all."""
    try:
        request = _locked_request(session, request_id)
        if find(session, request_id) is not None:
            raise PrintRefused("The print authorization for this request is already used")
        if request.version != version:
            raise RequestConflict("This request has changed. Reload it and try again")
        if request.status != RequestStatus.PRINT_READY:
            raise PrintRefused("Only a print-ready request can be printed")
        if blocker := print_once_blocker(request):
            raise PrintRefused(blocker)
        # Fail now, while nothing is consumed, if the account number cannot be read.
        account_crypto.decrypt(request.encrypted_account_no)

        config = printing.configuration(session, request.account_type)
        rows = serials.allocate(session, user, request_id, origin)
        ranges = [
            {
                "book_sequence": row.book_sequence,
                "assignment_no": row.assignment_no,
                "serial_start": row.serial_start,
                "serial_end": row.serial_end,
            }
            for row in rows
        ]
        now = datetime.now(UTC)
        number = session.scalar(select(func.nextval("print_job_no_seq")))
        job = PrintJob(
            job_number=f"PJ-{now.astimezone(BANK_TIMEZONE).year}-{number:06d}",
            request_id=request.id,
            template_id=config.template.id,
            template=config.template,
            template_version=config.template.version,
            serial_assignment_snapshot=ranges,
            customer_name_snapshot=request.customer_name,
            leaves_per_book=request.leaves_per_book,
            branch_address_snapshot=list(printing.address_lines(request.branch)),
            branch_micr_code_snapshot=request.branch.micr_code,
            account_code_snapshot=config.codes.account_code if config.codes else None,
            transaction_code_snapshot=config.codes.transaction_code if config.codes else None,
            authorization_consumed_at=now,
            authorization_consumed_by=user.id,
            print_attempt_count=1,
            print_locked=True,
        )
        snapshot = _snapshot(job)
        job.physical_sheet_count = snapshot.physical_sheet_count
        manifest = asdict(snapshot) | {"account_fingerprint": request.account_no_hash}
        job.print_data_manifest_hash = hashlib.sha256(
            json.dumps(manifest, sort_keys=True).encode()
        ).hexdigest()
        session.add(job)
        session.flush()
        for row in rows:
            session.add(
                ChequeBook(
                    request_id=request.id,
                    serial_assignment_id=row.id,
                    print_job_id=job.id,
                    book_status=BookStatus.AUTHORIZED,
                )
            )
        transition(session, request, RequestStatus.PRINT_ATTEMPT_CONSUMED, user, origin)
        request.version += 1
        _audit(session, "PRINT_AUTHORIZATION_CONSUMED", request, job, user, origin, {"books": ranges})
        session.commit()
    except (PrintRefused, RequestConflict, serials.AllocationRefused) as error:
        session.rollback()
        _record_refusal(session, user, request_id, str(error), origin)
        raise
    except Exception:
        session.rollback()
        raise
    return job


@dataclass(frozen=True)
class Output:
    job: PrintJob
    books: list[list[Sheet]]


def release_output(
    session: Session, user: User, request_id: int, version: int, origin: audit.Origin
) -> Output:
    """The restricted overlay with the full account number. Each release is counted and audited."""
    request, job = _locked_job(session, request_id, version)
    if job.outcome is not None:
        raise PrintRefused("This print job is closed and cannot be printed again")
    account_no = account_crypto.decrypt(request.encrypted_account_no)
    snapshot = _snapshot(job)
    books = [book_sheets(snapshot, n, account_no) for n in range(1, len(snapshot.books) + 1)]
    # The count starts at 1 with the job, which covers the first release.
    if job.output_released_at is None:
        job.output_released_at = datetime.now(UTC)
    else:
        job.print_attempt_count += 1
    _audit(
        session,
        "PRINT_OUTPUT_RELEASED",
        request,
        job,
        user,
        origin,
        {"print_number": job.print_attempt_count},
    )
    # Recorded before anything leaves.
    session.commit()
    return Output(job, books)


def _settle(job: PrintJob, allocation: AllocationStatus, book: BookStatus) -> None:
    for item in job.books:
        item.assignment.allocation_status = allocation
        item.book_status = book


def _quarantined(job: PrintJob) -> dict:
    ranges = [[b.assignment.serial_start, b.assignment.serial_end] for b in job.books]
    return {"ranges": ranges}


OPEN = (RequestStatus.PRINT_ATTEMPT_CONSUMED, RequestStatus.PRINTED_PENDING_VERIFICATION)


def _close(job: PrintJob, user: User, outcome: PrintOutcome) -> None:
    job.outcome = outcome
    job.outcome_recorded_at = datetime.now(UTC)
    job.printed_by = user.id


def _verification(
    session: Session,
    user: User,
    request: ChequeBookRequest,
    job: PrintJob,
    outcome: str,
    answers: dict[str, bool],
    comments: str | None,
) -> None:
    verification = PrintVerification(
        print_job_id=job.id,
        request_id=request.id,
        verified_by=user.id,
        verified_at=datetime.now(UTC),
        outcome=outcome,
        checklist_json=answers,
        comments=comments,
    )
    session.add(verification)
    session.flush()
    for item in job.books:
        item.verification_id = verification.id


def pass_print(
    session: Session,
    user: User,
    request_id: int,
    version: int,
    checklist: dict[str, bool],
    comments: str | None,
    origin: audit.Origin,
) -> PrintJob:
    """The books are correct: close the job, lock the serials and free the books for dispatch."""
    request, job = _locked_job(session, request_id, version)
    if request.status not in OPEN:
        raise PrintRefused("This print job is already closed")
    if set(checklist) - set(VERIFICATION_CHECKLIST):
        raise InvalidOutcome("Unknown checklist item")
    answers = {key: bool(checklist.get(key)) for key in VERIFICATION_CHECKLIST}
    if not all(answers.values()):
        raise InvalidOutcome("Every checklist item must be confirmed to pass")
    if job.output_released_at is None:
        raise PrintRefused("Print the cheques before passing them")

    if request.status == RequestStatus.PRINT_ATTEMPT_CONSUMED:
        _close(job, user, PrintOutcome.PRINTED)
        _settle(job, AllocationStatus.PRINTED, BookStatus.PRINTED)
        transition(session, request, RequestStatus.PRINTED_PENDING_VERIFICATION, user, origin)
        # The database allows one step at a time.
        session.flush()
    _verification(session, user, request, job, "PASS", answers, comments)
    _settle(job, AllocationStatus.VERIFIED, BookStatus.VERIFIED)
    transition(session, request, RequestStatus.PRINT_VERIFIED_APPROVED, user, origin, comments)
    request.version += 1
    details = {"verification": "PASS", "prints": job.print_attempt_count}
    _audit(session, "PRINT_VERIFIED", request, job, user, origin, details, comments)
    session.commit()
    session.refresh(job)
    return job


def cancel_print(
    session: Session,
    user: User,
    request_id: int,
    version: int,
    reason: str,
    origin: audit.Origin,
) -> PrintJob:
    """Give up on the job: its serials are blocked for good."""
    request, job = _locked_job(session, request_id, version)
    if request.status not in OPEN:
        raise PrintRefused("This print job is already closed")
    if job.outcome is None:
        _close(job, user, PrintOutcome.FAILED)
        job.outcome_remarks = reason
    else:
        # A job recorded as printed before reprinting existed cannot change: note the failure here.
        answers = {key: False for key in VERIFICATION_CHECKLIST}
        _verification(session, user, request, job, "FAIL", answers, reason)
    _settle(job, AllocationStatus.VOID, BookStatus.EXCEPTION)
    transition(session, request, RequestStatus.PRINT_EXCEPTION, user, origin, reason)
    request.version += 1
    details = _quarantined(job) | {"prints": job.print_attempt_count if job.output_released_at else 0}
    _audit(session, "PRINT_EXCEPTION", request, job, user, origin, details, reason)
    session.commit()
    session.refresh(job)
    return job
