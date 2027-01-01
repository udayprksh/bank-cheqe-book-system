"""The central print queue and the sample preview. Read only: nothing here allocates serials,
creates a print job or reveals a full account number."""

from dataclasses import dataclass
from datetime import UTC, date, datetime

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.application.requests import BANK_TIMEZONE, RequestNotFound
from app.domain.printing import CalibrationStatus, PrintSnapshot, sample_numbers
from app.domain.requests import RequestStatus
from app.domain.serials import group_for
from app.infrastructure.models import (
    Branch,
    ChequeBookRequest,
    ChequePrintCodeMapping,
    ChequePrintTemplate,
    SerialSequenceControl,
)


def queue(session: Session) -> list[ChequeBookRequest]:
    """Approved and not yet authorized, oldest first."""
    return list(
        session.scalars(
            select(ChequeBookRequest)
            .where(ChequeBookRequest.status == RequestStatus.PRINT_READY)
            .order_by(ChequeBookRequest.submitted_at, ChequeBookRequest.id)
        )
    )


def queued(session: Session, request_id: int) -> ChequeBookRequest:
    request = session.get(ChequeBookRequest, request_id)
    if request is None or request.status != RequestStatus.PRINT_READY:
        raise RequestNotFound
    return request


def sequence_for(session: Session, request: ChequeBookRequest) -> SerialSequenceControl:
    return session.get_one(SerialSequenceControl, group_for(request.account_type))


def address_lines(branch: Branch) -> tuple[str, ...]:
    street = (branch.address_line1, branch.address_line2)
    return (
        *(line for line in street if line),
        f"{branch.city}, {branch.district}",
        f"{branch.state} - {branch.pin_code}",
    )


def today() -> date:
    return datetime.now(UTC).astimezone(BANK_TIMEZONE).date()


@dataclass(frozen=True)
class Configuration:
    template: ChequePrintTemplate
    codes: ChequePrintCodeMapping | None


def configuration(session: Session, account_type: str) -> Configuration:
    codes = session.scalar(
        select(ChequePrintCodeMapping).where(
            ChequePrintCodeMapping.account_type == account_type,
            ChequePrintCodeMapping.active,
            ChequePrintCodeMapping.effective_from <= today(),
            or_(
                ChequePrintCodeMapping.effective_to.is_(None),
                ChequePrintCodeMapping.effective_to >= today(),
            ),
        )
    )
    template = session.scalars(
        select(ChequePrintTemplate).where(ChequePrintTemplate.active)
    ).one()
    return Configuration(template, codes)


def production_blockers(request: ChequeBookRequest, config: Configuration) -> list[str]:
    """Why no real cheque can be printed for this request."""
    found = []
    if config.template.calibration_status != CalibrationStatus.CALIBRATED:
        found.append("The print template is not calibrated against the physical stationery")
    if config.codes is None:
        found.append(f"No account and transaction codes are configured for {request.account_type}")
    if not request.branch.micr_code:
        found.append("The branch has no MICR code")
    found.append("MICR encoding, printer process and Bank Operations approval are outstanding")
    return found


def sample_snapshot(request: ChequeBookRequest, config: Configuration) -> PrintSnapshot:
    return PrintSnapshot(
        template_code=config.template.template_code,
        template_version=config.template.version,
        branch_address=address_lines(request.branch),
        micr_code=request.branch.micr_code,
        account_code=config.codes.account_code if config.codes else None,
        transaction_code=config.codes.transaction_code if config.codes else None,
        customer_name=request.customer_name,
        leaves_per_book=request.leaves_per_book,
        books=sample_numbers(request.book_count, request.leaves_per_book),
    )
