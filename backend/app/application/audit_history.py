"""Reading the audit trail. Nothing here can change it."""

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import String, case, cast, func, or_, select
from sqlalchemy.orm import Session, aliased

from app.infrastructure.models import AuditEvent, User

PAGE_SIZE = 100

MODULES = {
    "USER": "AUTH",
    "CHEQUE_BOOK_REQUEST": "REQUEST",
    "SERIAL_SEQUENCE": "SERIAL",
    "PRINT_JOB": "PRINT",
    "DISPATCH": "DISPATCH",
    "ENDPOINT": "ACCESS",
    "BRANCH": "MASTER",
}
# Events filed under another module than their record suggests.
EVENT_MODULES = {"SERIALS_ALLOCATED": "SERIAL", "PRINT_ONCE_REFUSED": "PRINT"}

# The only stored details shown. Anything else, such as request data, stays in the database.
DETAIL_KEYS = {
    "request_no": "Request",
    "requests": "Requests",
    "outcome": "Outcome",
    "verification": "Verification",
    "sheets_printed": "Sheets",
    "sequence_group": "Sequence",
    "ranges": "Serials",
    "copy_number": "Copy",
}


@dataclass(frozen=True)
class Entry:
    id: int
    occurred_at: datetime
    user: str
    action: str
    module: str
    record_id: str | None
    remarks: str | None
    details: str | None


@dataclass(frozen=True)
class Page:
    entries: list[Entry]
    total: int
    has_more: bool


def _text(value: object) -> str:
    if isinstance(value, list):
        # Serial ranges are pairs: 101-125.
        return ", ".join(
            f"{v[0]}-{v[1]}" if isinstance(v, list) else str(v) for v in value
        )
    return str(value)


def _details(after: dict | None) -> str | None:
    shown = [
        f"{label}: {_text(after[key])}" for key, label in DETAIL_KEYS.items() if after and key in after
    ]
    return "; ".join(shown) or None


def search(session: Session, term: str | None = None, before_id: int | None = None) -> Page:
    """Newest first. `before_id` continues from the last entry already shown."""
    module = case(
        *[(AuditEvent.event_type == event, name) for event, name in EVENT_MODULES.items()],
        *[(AuditEvent.entity_type == entity, name) for entity, name in MODULES.items()],
        else_=AuditEvent.entity_type,
    )
    # A user record is shown by username, not by its database id.
    named = aliased(User)
    subject = (
        select(named.username)
        .where(cast(named.id, String) == AuditEvent.entity_id)
        .scalar_subquery()
    )
    record = case((AuditEvent.entity_type == "USER", subject), else_=AuditEvent.entity_id)

    query = select(AuditEvent, User.username, module, record).outerjoin(
        User, AuditEvent.actor_id == User.id
    )
    term = (term or "").strip()
    if term:
        # autoescape: % and _ typed by the user are matched literally.
        match = [
            column.icontains(term, autoescape=True)
            for column in (
                User.username,
                User.full_name,
                module,
                record,
                AuditEvent.after_json["request_no"].astext,
                AuditEvent.after_json["requests"].astext,
            )
        ]
        # Actions are stored as PRINT_VERIFIED and read as "print verified".
        match.append(AuditEvent.event_type.icontains(term.replace(" ", "_"), autoescape=True))
        query = query.where(or_(*match))

    total = session.scalar(select(func.count()).select_from(query.subquery()))
    if before_id is not None:
        query = query.where(AuditEvent.id < before_id)
    rows = session.execute(query.order_by(AuditEvent.id.desc()).limit(PAGE_SIZE + 1)).all()
    entries = [
        Entry(
            id=event.id,
            occurred_at=event.occurred_at,
            user=username or ("unknown" if event.event_type == "LOGIN_FAILED" else "system"),
            action=event.event_type,
            module=module_name,
            record_id=record_id,
            remarks=event.reason,
            details=_details(event.after_json),
        )
        for event, username, module_name, record_id in rows[:PAGE_SIZE]
    ]
    return Page(entries, total, len(rows) > PAGE_SIZE)
