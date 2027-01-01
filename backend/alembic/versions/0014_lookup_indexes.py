"""Indexes for lookups that had none.

Revision ID: 0014
Revises: 0013
"""

from alembic import op

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None


INDEXES = (
    ("cheque_books", "request_id"),
    ("cheque_books", "print_job_id"),
    ("cheque_books", "dispatch_id"),
    ("dispatches", "branch_id"),
    ("serial_assignment_ledger", "branch_id"),
    ("audit_events", "entity_id"),
    ("audit_events", "actor_id"),
    ("cheque_book_requests", "status"),
)


def upgrade() -> None:
    for table, column in INDEXES:
        op.create_index(f"ix_{table}_{column}", table, [column])


def downgrade() -> None:
    for table, column in INDEXES:
        op.drop_index(f"ix_{table}_{column}", table_name=table)
