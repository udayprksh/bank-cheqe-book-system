"""Branch Master. There is no maintenance screen; branches are loaded from a CSV file."""

import csv
from collections.abc import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.application import audit
from app.infrastructure.models import Branch

REQUIRED = ("branch_code", "branch_name", "address_line1", "city", "district", "state", "pin_code")
# MICR codes are taken as given: no format is enforced until the bank supplies one.
OPTIONAL = ("address_line2", "micr_code")
COLUMNS = (*REQUIRED, *OPTIONAL, "active")
ACTIVE = {"yes": True, "no": False}


def _fields(row: dict, line: int) -> dict:
    values = {name: (row[name] or "").strip() for name in COLUMNS}
    if missing := [name for name in REQUIRED if not values[name]]:
        raise ValueError(f"Line {line}: missing {', '.join(missing)}")
    for name in (*REQUIRED, *OPTIONAL):
        limit = Branch.__table__.columns[name].type.length
        if len(values[name]) > limit:
            raise ValueError(f"Line {line}: {name} is longer than {limit} characters")
    if values["active"].lower() not in ACTIVE:
        raise ValueError(f"Line {line}: active must be yes or no")
    return (
        {name: values[name] for name in REQUIRED}
        | {name: values[name] or None for name in OPTIONAL}
        | {"active": ACTIVE[values["active"].lower()]}
    )


def load(session: Session, lines: Iterable[str]) -> tuple[int, int]:
    """Add new branches and update changed ones. Returns (added, updated).

    Nothing is deleted. Print jobs and dispatches keep the address they were made with.
    """
    reader = csv.DictReader(lines)
    if set(reader.fieldnames or ()) != set(COLUMNS):
        raise ValueError(f"The columns must be: {', '.join(COLUMNS)}")
    added = updated = 0
    seen: set[str] = set()
    for row in reader:
        fields = _fields(row, reader.line_num)
        code = fields["branch_code"]
        if code in seen:
            raise ValueError(f"Line {reader.line_num}: {code} appears twice")
        seen.add(code)
        branch = session.scalar(select(Branch).where(Branch.branch_code == code))
        before = None
        if branch is None:
            session.add(Branch(**fields))
            added += 1
        else:
            before = {name: getattr(branch, name) for name in fields}
            if before == fields:
                continue
            for name, value in fields.items():
                setattr(branch, name, value)
            updated += 1
        audit.record(
            session,
            "BRANCH_UPDATED" if before else "BRANCH_CREATED",
            entity_type="BRANCH",
            entity_id=code,
            before=before,
            after=fields,
            reason="command line",
        )
    session.flush()
    return added, updated
