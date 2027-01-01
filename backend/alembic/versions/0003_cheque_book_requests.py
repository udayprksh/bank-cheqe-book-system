"""Cheque book requests and their status history.

Revision ID: 0003
Revises: 0002
"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

TIMESTAMP = sa.DateTime(timezone=True)
STATUSES = (
    "SUBMITTED",
    "UNDER_REVIEW",
    "RETURNED",
    "RESUBMITTED",
    "REJECTED",
    "APPROVED",
    "PRINT_READY",
    "PRINT_ATTEMPT_CONSUMED",
    "PRINTED_PENDING_VERIFICATION",
    "PRINT_VERIFIED_APPROVED",
    "PRINT_EXCEPTION",
    "DISPATCHED",
    "RECEIVED",
    "COMPLETED",
)


def check(name: str, condition: str) -> sa.CheckConstraint:
    return sa.CheckConstraint(condition, name=op.f(f"ck_cheque_book_requests_{name}"))


def upgrade() -> None:
    op.execute("CREATE SEQUENCE request_no_seq")
    op.create_table(
        "cheque_book_requests",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("request_no", sa.String(20), nullable=False),
        sa.Column("branch_id", sa.Integer, nullable=False),
        sa.Column("created_by", sa.Integer, nullable=False),
        sa.Column("customer_name", sa.String(120), nullable=False),
        sa.Column("encrypted_account_no", sa.LargeBinary, nullable=False),
        sa.Column("account_no_hash", sa.String(64), nullable=False),
        sa.Column("account_last4", sa.String(4), nullable=False),
        sa.Column("account_type", sa.String(2), nullable=False),
        sa.Column("book_count", sa.Integer, nullable=False),
        sa.Column("leaves_per_book", sa.Integer, nullable=False),
        sa.Column("remarks", sa.String(500)),
        sa.Column("authorization_verified", sa.Boolean, nullable=False),
        sa.Column("authorization_reference", sa.String(100)),
        sa.Column("cbs_checked_at", TIMESTAMP, nullable=False),
        sa.Column("status", sa.String(40), nullable=False),
        sa.Column("version", sa.Integer, nullable=False),
        sa.Column("submitted_at", TIMESTAMP, nullable=False),
        sa.ForeignKeyConstraint(
            ["branch_id"], ["branches.id"], name="fk_cheque_book_requests_branch_id_branches"
        ),
        sa.ForeignKeyConstraint(
            ["created_by"], ["users.id"], name="fk_cheque_book_requests_created_by_users"
        ),
        sa.UniqueConstraint("request_no", name="uq_cheque_book_requests_request_no"),
        check("account_type", "account_type IN ('SB', 'CA', 'CC', 'OD')"),
        check("book_count", "book_count BETWEEN 1 AND 20"),
        check("leaves_per_book", "leaves_per_book IN (20, 25, 50, 100)"),
        check("status", "status IN (" + ", ".join(f"'{s}'" for s in STATUSES) + ")"),
        check("attested", "authorization_verified"),
    )
    op.create_index(
        "ix_cheque_book_requests_account_no_hash", "cheque_book_requests", ["account_no_hash"]
    )
    op.create_index(
        "ix_cheque_book_requests_branch_submitted",
        "cheque_book_requests",
        ["branch_id", "submitted_at"],
    )
    op.create_table(
        "request_history",
        sa.Column("id", sa.BigInteger, primary_key=True),
        sa.Column("request_id", sa.Integer, nullable=False),
        sa.Column("from_status", sa.String(40)),
        sa.Column("to_status", sa.String(40), nullable=False),
        sa.Column("actor_id", sa.Integer, nullable=False),
        sa.Column("reason", sa.String(500)),
        sa.Column("correlation_id", sa.String(64)),
        sa.Column("occurred_at", TIMESTAMP, server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(
            ["request_id"],
            ["cheque_book_requests.id"],
            name="fk_request_history_request_id_cheque_book_requests",
        ),
        sa.ForeignKeyConstraint(
            ["actor_id"], ["users.id"], name="fk_request_history_actor_id_users"
        ),
    )
    op.create_index("ix_request_history_request_id", "request_history", ["request_id"])
    op.execute(
        """
        CREATE FUNCTION reject_append_only_change() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION '% is append-only', TG_TABLE_NAME;
        END $$
        """
    )
    op.execute(
        "CREATE TRIGGER request_history_append_only BEFORE UPDATE OR DELETE OR TRUNCATE "
        "ON request_history FOR EACH STATEMENT EXECUTE FUNCTION reject_append_only_change()"
    )


def downgrade() -> None:
    op.drop_table("request_history")
    op.execute("DROP FUNCTION reject_append_only_change()")
    op.drop_table("cheque_book_requests")
    op.execute("DROP SEQUENCE request_no_seq")
