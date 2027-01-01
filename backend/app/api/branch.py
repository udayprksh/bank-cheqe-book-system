"""Branch User routes. The branch always comes from the signed-in user."""

from dataclasses import fields
from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator
from sqlalchemy.orm import Session

from app.api import free_text
from app.api.deps import branch_scope, origin_of, require_branch_user
from app.api.schemas import HistoryEntry, Summary
from app.application import requests
from app.domain.requests import MAX_BOOKS, MIN_BOOKS
from app.infrastructure.database import get_session
from app.infrastructure.models import ChequeBookRequest, User

router = APIRouter(prefix="/branch", tags=["branch"])

# Printable text only: no control characters.
PRINTABLE = r"^[^\x00-\x1f\x7f]*$"
Name = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120, pattern=PRINTABLE)
]
AccountNo = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[0-9]{6,20}$")]


class RequestFields(BaseModel):
    model_config = ConfigDict(extra="forbid")

    customer_name: Name
    account_type: Literal["SB", "CA", "CC", "OD"]
    book_count: int = Field(ge=MIN_BOOKS, le=MAX_BOOKS, strict=True)
    leaves_per_book: int = Field(strict=True)
    remarks: str | None = Field(default=None, max_length=500)
    authorization_reference: str | None = Field(default=None, max_length=100)
    cbs_verified: Literal[True]

    @field_validator("remarks", "authorization_reference")
    @classmethod
    def blank_is_none(cls, value: str | None) -> str | None:
        return (value or "").strip() or None

    no_account = field_validator("customer_name", "remarks", "authorization_reference")(
        free_text.check
    )

    def details(self) -> requests.RequestDetails:
        return requests.RequestDetails(
            **{f.name: getattr(self, f.name) for f in fields(requests.RequestDetails)}
        )


class NewRequest(RequestFields):
    account_number: AccountNo

    @model_validator(mode="after")
    def number_only_in_its_own_field(self):
        typed = (self.customer_name, self.remarks, self.authorization_reference)
        if free_text.contains(self.account_number, *typed):
            raise ValueError(free_text.MESSAGE)
        return self


class Resubmission(RequestFields):
    account_number: AccountNo | None = None
    version: int


class ProductOut(BaseModel):
    code: str
    name: str
    leaves: list[int]


class Detail(Summary):
    remarks: str | None
    authorization_reference: str | None
    cbs_checked_at: datetime
    version: int
    possible_duplicate: bool
    history: list[HistoryEntry]

    @classmethod
    def of(cls, session: Session, r: ChequeBookRequest) -> "Detail":
        return cls(
            **Summary.values(r),
            remarks=r.remarks,
            authorization_reference=r.authorization_reference,
            cbs_checked_at=r.cbs_checked_at,
            version=r.version,
            possible_duplicate=requests.has_open_duplicate(session, r),
            history=[
                HistoryEntry(
                    from_status=h.from_status,
                    to_status=h.to_status,
                    actor=h.actor.full_name,
                    # Only reasons meant for the branch. A duplicate override may
                    # mention another branch's request.
                    reason=h.reason if h.to_status in ("RETURNED", "REJECTED") else None,
                    occurred_at=h.occurred_at,
                )
                for h in r.history
            ],
        )


class Counts(BaseModel):
    total: int
    submitted: int
    printed: int
    dispatched: int
    received: int


class Dashboard(BaseModel):
    counts: Counts
    recent: list[Summary]


def summaries(items: list[ChequeBookRequest]) -> list[Summary]:
    return [Summary(**Summary.values(r)) for r in items]


@router.get("/products", dependencies=[Depends(require_branch_user)])
def products(session: Session = Depends(get_session)) -> list[ProductOut]:
    by_code: dict[str, ProductOut] = {}
    for p in requests.active_products(session):
        item = by_code.setdefault(
            p.product_code, ProductOut(code=p.product_code, name=p.product_name, leaves=[])
        )
        item.leaves.append(p.leaves_count)
    return list(by_code.values())


@router.get("/dashboard")
def dashboard(
    branch_id: int = Depends(branch_scope), session: Session = Depends(get_session)
) -> Dashboard:
    return Dashboard(
        counts=Counts(**requests.dashboard_counts(session, branch_id)),
        recent=summaries(requests.list_for_branch(session, branch_id, limit=6)),
    )


@router.get("/requests")
def history(
    branch_id: int = Depends(branch_scope), session: Session = Depends(get_session)
) -> list[Summary]:
    return summaries(requests.list_for_branch(session, branch_id))


@router.post("/requests", status_code=201)
def submit(
    body: NewRequest,
    request: Request,
    user: User = Depends(require_branch_user),
    session: Session = Depends(get_session),
) -> Detail:
    try:
        created = requests.submit(
            session, user, body.details(), body.account_number, origin_of(request)
        )
    except requests.InvalidRequest as error:
        raise HTTPException(422, str(error)) from None
    return Detail.of(session, created)


@router.get("/requests/{request_id}")
def detail(
    request_id: int,
    request: Request,
    user: User = Depends(require_branch_user),
    session: Session = Depends(get_session),
) -> Detail:
    try:
        found = requests.get_own(session, user, request_id, origin_of(request))
    except requests.RequestNotFound:
        raise HTTPException(404, "Request not found") from None
    return Detail.of(session, found)


@router.post("/requests/{request_id}/resubmit")
def resubmit(
    request_id: int,
    body: Resubmission,
    request: Request,
    user: User = Depends(require_branch_user),
    session: Session = Depends(get_session),
) -> Detail:
    try:
        updated = requests.resubmit(
            session,
            user,
            request_id,
            body.version,
            body.details(),
            body.account_number,
            origin_of(request),
        )
    except requests.InvalidRequest as error:
        raise HTTPException(422, str(error)) from None
    except requests.RequestNotFound:
        raise HTTPException(404, "Request not found") from None
    except requests.RequestConflict as error:
        raise HTTPException(409, str(error)) from None
    return Detail.of(session, updated)
