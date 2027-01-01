"""Audit History. Admin only, and read only: no route writes, edits or removes an event."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.application import audit_history
from app.infrastructure.database import get_session

router = APIRouter(prefix="/admin/audit", tags=["audit"], dependencies=[Depends(require_admin)])


@router.get("")
def history(
    search: str | None = Query(default=None, max_length=100),
    before_id: int | None = Query(default=None, ge=1),
    session: Session = Depends(get_session),
) -> audit_history.Page:
    return audit_history.search(session, search, before_id)
