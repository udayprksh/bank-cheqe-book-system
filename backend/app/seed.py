"""Synthetic demo data for development only. The logins are those shown in the approved prototype."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.application.users import create_user
from app.domain.access import Role
from app.infrastructure.models import Branch, User

BRANCHES = [
    {
        "branch_code": "BR001",
        "branch_name": "Main Branch",
        "address_line1": "1 Sample Road",
        "city": "Sample City",
        "district": "Sample District",
        "state": "Sample State",
        "pin_code": "000001",
        "micr_code": "TEST-MICR-001",
    },
    {
        "branch_code": "BR002",
        "branch_name": "Market Branch",
        "address_line1": "2 Example Street",
        "city": "Sample City",
        "district": "Sample District",
        "state": "Sample State",
        "pin_code": "000002",
        "micr_code": "TEST-MICR-002",
    },
]

# username, full name, password, role, branch
USERS = [
    ("branch1", "Branch User", "Branch@123", Role.BRANCH, "BR001"),
    ("branch2", "Branch User Two", "Branch@123", Role.BRANCH, "BR002"),
    ("admin", "Head Office Admin", "Admin@123", Role.ADMIN, None),
]


def seed_demo(session: Session) -> None:
    """Add whatever is missing. Existing rows, including user status, are left alone."""
    for data in BRANCHES:
        if not session.scalar(select(Branch).where(Branch.branch_code == data["branch_code"])):
            session.add(Branch(**data))
    session.flush()
    for username, full_name, password, role, branch_code in USERS:
        if not session.scalar(select(User).where(User.username == username)):
            create_user(
                session,
                username=username,
                full_name=full_name,
                password=password,
                role=role,
                branch_code=branch_code,
            )
