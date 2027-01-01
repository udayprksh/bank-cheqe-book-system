"""Central print queue and sample preview. Admin only, and read only.

Print Once itself is in `api/print_jobs.py`."""

from dataclasses import asdict

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.application import print_jobs, printing
from app.application.requests import RequestNotFound
from app.domain.printing import PRODUCTION_OUTPUT_ENABLED, book_sheets, sheet_count
from app.domain.serials import SequenceGroup
from app.infrastructure.database import get_session
from app.infrastructure.models import ChequeBookRequest

router = APIRouter(
    prefix="/admin/print-queue", tags=["printing"], dependencies=[Depends(require_admin)]
)


class QueueItem(BaseModel):
    id: int
    request_no: str
    branch_code: str
    branch_name: str
    account_type: str
    sequence_group: SequenceGroup
    next_serial: int
    sequence_active: bool
    book_count: int
    leaves_per_book: int
    sheet_count: int

    @classmethod
    def values(cls, session: Session, r: ChequeBookRequest) -> dict:
        sequence = printing.sequence_for(session, r)
        return {
            "id": r.id,
            "request_no": r.request_no,
            "branch_code": r.branch.branch_code,
            "branch_name": r.branch.branch_name,
            "account_type": r.account_type,
            "sequence_group": sequence.sequence_group,
            "next_serial": sequence.next_serial,
            "sequence_active": sequence.active,
            "book_count": r.book_count,
            "leaves_per_book": r.leaves_per_book,
            "sheet_count": r.book_count * sheet_count(r.leaves_per_book),
        }


class Template(BaseModel):
    code: str
    version: int
    calibration_status: str


class JobDetails(QueueItem):
    customer_name: str
    masked_account_no: str
    sheets_per_book: int
    branch_address: list[str]
    micr_code: str | None
    account_code: str | None
    transaction_code: str | None
    template: Template
    production_output_enabled: bool
    production_blockers: list[str]
    version: int
    # Why Print Once cannot be used here and now, if it cannot.
    print_once_blocker: str | None


class Leaf(BaseModel):
    position: str
    branch_address: list[str]
    account_number: str
    customer_name: str
    cheque_number: str
    micr_code: str | None
    account_code: str | None
    transaction_code: str | None


class Sheet(BaseModel):
    sheet_number: int
    leaves: list[Leaf | None]


class Preview(BaseModel):
    sample: bool = True
    book_sequence: int
    book_count: int
    sheets: list[Sheet]


def _queued(session: Session, request_id: int) -> ChequeBookRequest:
    try:
        return printing.queued(session, request_id)
    except RequestNotFound:
        raise HTTPException(404, "That request is not in the print queue") from None


@router.get("")
def print_queue(session: Session = Depends(get_session)) -> list[QueueItem]:
    return [QueueItem(**QueueItem.values(session, r)) for r in printing.queue(session)]


@router.get("/{request_id}")
def job_details(request_id: int, session: Session = Depends(get_session)) -> JobDetails:
    r = _queued(session, request_id)
    config = printing.configuration(session, r.account_type)
    return JobDetails(
        **QueueItem.values(session, r),
        customer_name=r.customer_name,
        masked_account_no=f"••••••{r.account_last4}",
        sheets_per_book=sheet_count(r.leaves_per_book),
        branch_address=list(printing.address_lines(r.branch)),
        micr_code=r.branch.micr_code,
        account_code=config.codes.account_code if config.codes else None,
        transaction_code=config.codes.transaction_code if config.codes else None,
        template=Template(
            code=config.template.template_code,
            version=config.template.version,
            calibration_status=config.template.calibration_status,
        ),
        production_output_enabled=PRODUCTION_OUTPUT_ENABLED,
        production_blockers=printing.production_blockers(r, config),
        version=r.version,
        print_once_blocker=print_jobs.print_once_blocker(r)
        or (None if printing.sequence_for(session, r).active else "The sequence is paused"),
    )


@router.get("/{request_id}/preview")
def preview(
    request_id: int,
    book: int = Query(1, ge=1),
    session: Session = Depends(get_session),
) -> Preview:
    r = _queued(session, request_id)
    if book > r.book_count:
        raise HTTPException(404, "This request has no such book")
    snapshot = printing.sample_snapshot(r, printing.configuration(session, r.account_type))
    # The preview is not the restricted output, so the account number stays masked.
    sheets = book_sheets(snapshot, book, f"••••••{r.account_last4}")
    return Preview(
        book_sequence=book,
        book_count=r.book_count,
        sheets=[Sheet(**asdict(sheet)) for sheet in sheets],
    )
