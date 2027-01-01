"""Dispatches, their books and printed slip copies.

Revision ID: 0007
Revises: 0006
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None

TIMESTAMP = sa.DateTime(timezone=True)


def check(table: str, name: str, condition: str) -> sa.CheckConstraint:
    return sa.CheckConstraint(condition, name=op.f(f"ck_{table}_{name}"))


def fk(table: str, column: str, target: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint([column], [f"{target}.id"], name=f"fk_{table}_{column}_{target}")


def upgrade() -> None:
    op.execute("CREATE SEQUENCE dispatch_no_seq")
    op.create_table(
        "dispatches",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("dispatch_no", sa.String(20), nullable=False),
        sa.Column("slip_no", sa.String(20), nullable=False),
        sa.Column("branch_id", sa.Integer, nullable=False),
        sa.Column("delivery_address_snapshot", postgresql.JSONB, nullable=False),
        sa.Column("status", sa.String(10), nullable=False),
        sa.Column("version", sa.Integer, nullable=False),
        sa.Column("mode", sa.String(20), nullable=False),
        sa.Column("courier_name", sa.String(100)),
        sa.Column("tracking_no", sa.String(100)),
        sa.Column("dispatch_date", sa.Date, nullable=False),
        sa.Column("remarks", sa.String(500)),
        sa.Column("created_by", sa.Integer, nullable=False),
        sa.Column("created_at", TIMESTAMP, nullable=False),
        sa.Column("dispatched_by", sa.Integer),
        sa.Column("dispatched_at", TIMESTAMP),
        sa.Column("discrepancy_note", sa.String(500)),
        sa.Column("discrepancy_reported_by", sa.Integer),
        sa.Column("discrepancy_reported_at", TIMESTAMP),
        sa.Column("received_by", sa.Integer),
        sa.Column("received_at", TIMESTAMP),
        sa.Column("receipt_remarks", sa.String(500)),
        fk("dispatches", "branch_id", "branches"),
        fk("dispatches", "created_by", "users"),
        fk("dispatches", "dispatched_by", "users"),
        fk("dispatches", "discrepancy_reported_by", "users"),
        fk("dispatches", "received_by", "users"),
        sa.UniqueConstraint("dispatch_no", name="uq_dispatches_dispatch_no"),
        sa.UniqueConstraint("slip_no", name="uq_dispatches_slip_no"),
        check("dispatches", "status", "status IN ('PREPARED', 'DISPATCHED', 'RECEIVED')"),
        check("dispatches", "mode", "mode IN ('COURIER', 'BANK_MESSENGER', 'OTHER')"),
    )
    op.create_table(
        "dispatch_items",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("dispatch_id", sa.Integer, nullable=False),
        sa.Column("cheque_book_id", sa.Integer, nullable=False),
        sa.Column("serial_assignment_id", sa.BigInteger, nullable=False),
        sa.Column("serial_start_snapshot", sa.BigInteger, nullable=False),
        sa.Column("serial_end_snapshot", sa.BigInteger, nullable=False),
        fk("dispatch_items", "dispatch_id", "dispatches"),
        fk("dispatch_items", "cheque_book_id", "cheque_books"),
        # Named by hand to stay within PostgreSQL's 63 characters.
        sa.ForeignKeyConstraint(
            ["serial_assignment_id"],
            ["serial_assignment_ledger.id"],
            name="fk_dispatch_items_serial_assignment_id",
        ),
        # A book is dispatched once.
        sa.UniqueConstraint("cheque_book_id", name="uq_dispatch_items_cheque_book_id"),
        sa.UniqueConstraint("serial_assignment_id", name="uq_dispatch_items_serial_assignment_id"),
    )
    op.create_index("ix_dispatch_items_dispatch_id", "dispatch_items", ["dispatch_id"])
    op.create_table(
        "dispatch_slips",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("dispatch_id", sa.Integer, nullable=False),
        sa.Column("copy_number", sa.Integer, nullable=False),
        sa.Column("duplicate_flag", sa.Boolean, nullable=False),
        sa.Column("printed_at", TIMESTAMP, nullable=False),
        sa.Column("printed_by", sa.Integer, nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=False),
        fk("dispatch_slips", "dispatch_id", "dispatches"),
        fk("dispatch_slips", "printed_by", "users"),
        sa.UniqueConstraint("dispatch_id", "copy_number", name="uq_dispatch_slips_dispatch_copy"),
    )
    op.add_column("cheque_books", sa.Column("dispatch_id", sa.Integer))
    op.create_foreign_key(
        "fk_cheque_books_dispatch_id_dispatches",
        "cheque_books",
        "dispatches",
        ["dispatch_id"],
        ["id"],
    )

    # PREPARED -> DISPATCHED -> RECEIVED. Handover details freeze once the parcel has left.
    op.execute(
        """
        CREATE FUNCTION protect_dispatch() RETURNS trigger LANGUAGE plpgsql AS $$
        DECLARE
            fixed text[] := ARRAY['dispatch_no', 'slip_no', 'branch_id',
                'delivery_address_snapshot', 'created_by', 'created_at'];
            handover text[] := ARRAY['mode', 'courier_name', 'tracking_no', 'dispatch_date',
                'remarks', 'dispatched_by', 'dispatched_at'];
            name text;
        BEGIN
            FOREACH name IN ARRAY
                fixed || CASE WHEN OLD.status = 'PREPARED' THEN '{}'::text[] ELSE handover END
            LOOP
                IF to_jsonb(NEW) -> name IS DISTINCT FROM to_jsonb(OLD) -> name THEN
                    RAISE EXCEPTION 'dispatches column % cannot change', name;
                END IF;
            END LOOP;
            IF OLD.status = 'RECEIVED' THEN
                RAISE EXCEPTION 'A received dispatch cannot change';
            END IF;
            IF NEW.status <> OLD.status AND NOT (
                (OLD.status = 'PREPARED' AND NEW.status = 'DISPATCHED')
                OR (OLD.status = 'DISPATCHED' AND NEW.status = 'RECEIVED')
            ) THEN
                RAISE EXCEPTION 'A dispatch cannot go from % to %', OLD.status, NEW.status;
            END IF;
            RETURN NEW;
        END $$
        """
    )
    op.execute(
        "CREATE TRIGGER dispatches_protected BEFORE UPDATE ON dispatches "
        "FOR EACH ROW EXECUTE FUNCTION protect_dispatch()"
    )
    for table, events in (
        ("dispatches", "DELETE OR TRUNCATE"),
        ("dispatch_items", "UPDATE OR DELETE OR TRUNCATE"),
        ("dispatch_slips", "UPDATE OR DELETE OR TRUNCATE"),
    ):
        op.execute(
            f"CREATE TRIGGER {table}_append_only BEFORE {events} ON {table} "
            "FOR EACH STATEMENT EXECUTE FUNCTION reject_append_only_change()"
        )


def downgrade() -> None:
    op.drop_constraint("fk_cheque_books_dispatch_id_dispatches", "cheque_books")
    op.drop_column("cheque_books", "dispatch_id")
    op.drop_table("dispatch_slips")
    op.drop_table("dispatch_items")
    op.drop_table("dispatches")
    op.execute("DROP FUNCTION protect_dispatch()")
    op.execute("DROP SEQUENCE dispatch_no_seq")
