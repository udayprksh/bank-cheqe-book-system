"""Request fields shown to both roles. The account number is only ever sent masked."""

from datetime import datetime

from pydantic import BaseModel

from app.infrastructure.models import ChequeBookRequest


class Summary(BaseModel):
    id: int
    request_no: str
    customer_name: str
    masked_account_no: str
    account_type: str
    book_count: int
    leaves_per_book: int
    status: str
    submitted_at: datetime

    @classmethod
    def values(cls, r: ChequeBookRequest) -> dict:
        return {
            "id": r.id,
            "request_no": r.request_no,
            "customer_name": r.customer_name,
            "masked_account_no": f"••••••{r.account_last4}",
            "account_type": r.account_type,
            "book_count": r.book_count,
            "leaves_per_book": r.leaves_per_book,
            "status": r.status,
            "submitted_at": r.submitted_at,
        }


class HistoryEntry(BaseModel):
    from_status: str | None
    to_status: str
    actor: str
    reason: str | None
    occurred_at: datetime
