"""Global serial counters and the per-book assignment ledger.

Revision ID: 0004
Revises: 0003
"""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

TIMESTAMP = sa.DateTime(timezone=True)
CONTROLS = "serial_sequence_controls"
LEDGER = "serial_assignment_ledger"
GROUPS = ("SB", "CA_FAMILY")


def check(table: str, name: str, condition: str) -> sa.CheckConstraint:
    return sa.CheckConstraint(condition, name=op.f(f"ck_{table}_{name}"))


def fk(table: str, column: str, target: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint([column], [f"{target}.id"], name=f"fk_{table}_{column}_{target}")


def upgrade() -> None:
    controls = op.create_table(
        CONTROLS,
        sa.Column("sequence_group", sa.String(10), primary_key=True),
        # Numeric width, prefix or check digit: none until the bank specifies one (B1).
        sa.Column("serial_format", sa.String(50)),
        sa.Column("last_allocated_serial", sa.BigInteger, nullable=False),
        sa.Column("next_serial", sa.BigInteger, nullable=False),
        sa.Column("active", sa.Boolean, nullable=False),
        sa.Column("version", sa.Integer, nullable=False),
        sa.Column("updated_by", sa.Integer),
        sa.Column("updated_at", TIMESTAMP, server_default=sa.func.now(), nullable=False),
        fk(CONTROLS, "updated_by", "users"),
        check(CONTROLS, "group", "sequence_group IN ('SB', 'CA_FAMILY')"),
        check(
            CONTROLS,
            "serials",
            "next_serial >= 101 AND next_serial = last_allocated_serial + 1",
        ),
    )
    op.bulk_insert(
        controls,
        [
            {
                "sequence_group": group,
                "last_allocated_serial": 100,
                "next_serial": 101,
                "active": True,
                "version": 1,
            }
            for group in GROUPS
        ],
    )

    op.execute("CREATE SEQUENCE assignment_no_seq")
    op.create_table(
        LEDGER,
        sa.Column("id", sa.BigInteger, primary_key=True),
        sa.Column("assignment_no", sa.String(20), nullable=False),
        sa.Column("request_id", sa.Integer, nullable=False),
        sa.Column("book_sequence", sa.Integer, nullable=False),
        sa.Column("branch_id", sa.Integer, nullable=False),
        sa.Column("account_reference", sa.String(64), nullable=False),
        sa.Column("masked_account_no", sa.String(20), nullable=False),
        sa.Column("account_type", sa.String(2), nullable=False),
        sa.Column("sequence_group", sa.String(10), nullable=False),
        sa.Column("serial_start", sa.BigInteger, nullable=False),
        sa.Column("serial_end", sa.BigInteger, nullable=False),
        sa.Column("leaves_count", sa.Integer, nullable=False),
        sa.Column("allocated_by", sa.Integer, nullable=False),
        sa.Column("allocated_at", TIMESTAMP, server_default=sa.func.now(), nullable=False),
        sa.Column("allocation_status", sa.String(10), nullable=False),
        fk(LEDGER, "request_id", "cheque_book_requests"),
        fk(LEDGER, "branch_id", "branches"),
        fk(LEDGER, "allocated_by", "users"),
        # Named by hand: the usual pattern would exceed PostgreSQL's 63 characters.
        sa.ForeignKeyConstraint(
            ["sequence_group"],
            [f"{CONTROLS}.sequence_group"],
            name=f"fk_{LEDGER}_sequence_group",
        ),
        sa.UniqueConstraint("assignment_no", name=f"uq_{LEDGER}_assignment_no"),
        sa.UniqueConstraint("request_id", "book_sequence", name=f"uq_{LEDGER}_request_book"),
        check(LEDGER, "book_sequence", "book_sequence >= 1"),
        check(LEDGER, "leaves_count", "leaves_count IN (20, 25, 50, 100)"),
        check(
            LEDGER,
            "range",
            "serial_start >= 101 AND serial_end = serial_start + leaves_count - 1",
        ),
        check(
            LEDGER,
            "group_matches_type",
            "(sequence_group = 'SB' AND account_type = 'SB') OR "
            "(sequence_group = 'CA_FAMILY' AND account_type IN ('CA', 'CC', 'OD'))",
        ),
        check(
            LEDGER,
            "status",
            "allocation_status IN "
            "('ALLOCATED', 'PRINTED', 'VERIFIED', 'DISPATCHED', 'RECEIVED', 'VOID')",
        ),
    )
    # No two books in a group may share a serial. One constraint per group, so that
    # plain range indexes are enough and no database extension is needed.
    for group in GROUPS:
        op.execute(
            f"ALTER TABLE {LEDGER} ADD CONSTRAINT ex_{LEDGER}_{group.lower()}_overlap "
            "EXCLUDE USING gist (int8range(serial_start, serial_end, '[]') WITH &&) "
            f"WHERE (sequence_group = '{group}')"
        )

    # Only the lifecycle status of a ledger row may ever change.
    op.execute(
        f"""
        CREATE FUNCTION protect_serial_assignment() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF to_jsonb(NEW) - 'allocation_status' <> to_jsonb(OLD) - 'allocation_status' THEN
                RAISE EXCEPTION '{LEDGER} allocation columns are immutable';
            END IF;
            RETURN NEW;
        END $$
        """
    )
    op.execute(
        f"CREATE TRIGGER {LEDGER}_immutable BEFORE UPDATE ON {LEDGER} "
        "FOR EACH ROW EXECUTE FUNCTION protect_serial_assignment()"
    )
    op.execute(
        f"CREATE TRIGGER {LEDGER}_no_delete BEFORE DELETE OR TRUNCATE ON {LEDGER} "
        "FOR EACH STATEMENT EXECUTE FUNCTION reject_append_only_change()"
    )

    # A counter only moves forward and is never removed.
    op.execute(
        f"""
        CREATE FUNCTION protect_serial_counter() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF NEW.sequence_group <> OLD.sequence_group OR NEW.next_serial < OLD.next_serial THEN
                RAISE EXCEPTION '{CONTROLS} cannot move backwards or change group';
            END IF;
            RETURN NEW;
        END $$
        """
    )
    op.execute(
        f"CREATE TRIGGER {CONTROLS}_forward_only BEFORE UPDATE ON {CONTROLS} "
        "FOR EACH ROW EXECUTE FUNCTION protect_serial_counter()"
    )
    op.execute(
        f"CREATE TRIGGER {CONTROLS}_no_delete BEFORE DELETE OR TRUNCATE ON {CONTROLS} "
        "FOR EACH STATEMENT EXECUTE FUNCTION reject_append_only_change()"
    )


def downgrade() -> None:
    op.drop_table(LEDGER)
    op.execute("DROP SEQUENCE assignment_no_seq")
    op.execute("DROP FUNCTION protect_serial_assignment()")
    op.drop_table(CONTROLS)
    op.execute("DROP FUNCTION protect_serial_counter()")
