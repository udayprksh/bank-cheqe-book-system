"""Print jobs, cheque books and physical verification.

Revision ID: 0006
Revises: 0005
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None

TIMESTAMP = sa.DateTime(timezone=True)
JOBS = "print_jobs"
BOOKS = "cheque_books"
VERIFICATIONS = "print_verifications"

# Written when the authorization is consumed and never changed afterwards.
MUTABLE_JOB_COLUMNS = (
    "output_released_at",
    "outcome",
    "outcome_recorded_at",
    "printed_by",
    "sheets_printed",
    "print_location",
    "stationery_batch_ref",
    "outcome_remarks",
)


def check(table: str, name: str, condition: str) -> sa.CheckConstraint:
    return sa.CheckConstraint(condition, name=op.f(f"ck_{table}_{name}"))


def fk(table: str, column: str, target: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint([column], [f"{target}.id"], name=f"fk_{table}_{column}_{target}")


def upgrade() -> None:
    op.execute("CREATE SEQUENCE print_job_no_seq")
    op.create_table(
        JOBS,
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("job_number", sa.String(20), nullable=False),
        sa.Column("request_id", sa.Integer, nullable=False),
        sa.Column("template_id", sa.Integer, nullable=False),
        sa.Column("template_version", sa.Integer, nullable=False),
        sa.Column("serial_assignment_snapshot", postgresql.JSONB, nullable=False),
        sa.Column("customer_name_snapshot", sa.String(120), nullable=False),
        sa.Column("leaves_per_book", sa.Integer, nullable=False),
        sa.Column("branch_address_snapshot", postgresql.JSONB, nullable=False),
        sa.Column("branch_micr_code_snapshot", sa.String(20)),
        sa.Column("account_code_snapshot", sa.String(20)),
        sa.Column("transaction_code_snapshot", sa.String(20)),
        sa.Column("physical_sheet_count", sa.Integer, nullable=False),
        sa.Column("print_data_manifest_hash", sa.String(64), nullable=False),
        sa.Column("authorization_consumed_at", TIMESTAMP, nullable=False),
        sa.Column("authorization_consumed_by", sa.Integer, nullable=False),
        sa.Column("print_attempt_count", sa.Integer, nullable=False),
        sa.Column("print_locked", sa.Boolean, nullable=False),
        sa.Column("output_released_at", TIMESTAMP),
        sa.Column("outcome", sa.String(10)),
        sa.Column("outcome_recorded_at", TIMESTAMP),
        sa.Column("printed_by", sa.Integer),
        sa.Column("sheets_printed", sa.Integer),
        sa.Column("print_location", sa.String(100)),
        sa.Column("stationery_batch_ref", sa.String(100)),
        sa.Column("outcome_remarks", sa.String(500)),
        fk(JOBS, "request_id", "cheque_book_requests"),
        fk(JOBS, "template_id", "cheque_print_templates"),
        fk(JOBS, "authorization_consumed_by", "users"),
        fk(JOBS, "printed_by", "users"),
        sa.UniqueConstraint("job_number", name=f"uq_{JOBS}_job_number"),
        # One authorization per request, ever.
        sa.UniqueConstraint("request_id", name=f"uq_{JOBS}_request_id"),
        check(JOBS, "one_attempt", "print_attempt_count = 1"),
        check(JOBS, "locked", "print_locked"),
        check(JOBS, "outcome", "outcome IN ('PRINTED', 'FAILED', 'UNCERTAIN')"),
    )
    op.create_table(
        VERIFICATIONS,
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("print_job_id", sa.Integer, nullable=False),
        sa.Column("request_id", sa.Integer, nullable=False),
        sa.Column("verified_by", sa.Integer, nullable=False),
        sa.Column("verified_at", TIMESTAMP, nullable=False),
        sa.Column("outcome", sa.String(4), nullable=False),
        sa.Column("checklist_json", postgresql.JSONB, nullable=False),
        sa.Column("comments", sa.String(500)),
        fk(VERIFICATIONS, "print_job_id", JOBS),
        fk(VERIFICATIONS, "request_id", "cheque_book_requests"),
        fk(VERIFICATIONS, "verified_by", "users"),
        sa.UniqueConstraint("print_job_id", name=f"uq_{VERIFICATIONS}_print_job_id"),
        check(VERIFICATIONS, "outcome", "outcome IN ('PASS', 'FAIL')"),
    )
    op.create_table(
        BOOKS,
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("request_id", sa.Integer, nullable=False),
        sa.Column("serial_assignment_id", sa.BigInteger, nullable=False),
        sa.Column("print_job_id", sa.Integer, nullable=False),
        sa.Column("verification_id", sa.Integer),
        sa.Column("book_status", sa.String(10), nullable=False),
        sa.Column("received_at", TIMESTAMP),
        fk(BOOKS, "request_id", "cheque_book_requests"),
        # Named by hand to stay within PostgreSQL's 63 characters.
        sa.ForeignKeyConstraint(
            ["serial_assignment_id"],
            ["serial_assignment_ledger.id"],
            name=f"fk_{BOOKS}_serial_assignment_id",
        ),
        fk(BOOKS, "print_job_id", JOBS),
        fk(BOOKS, "verification_id", VERIFICATIONS),
        sa.UniqueConstraint("serial_assignment_id", name=f"uq_{BOOKS}_serial_assignment_id"),
        check(
            BOOKS,
            "status",
            "book_status IN "
            "('AUTHORIZED', 'PRINTED', 'VERIFIED', 'EXCEPTION', 'DISPATCHED', 'RECEIVED')",
        ),
    )

    columns = ", ".join(f"'{name}'" for name in MUTABLE_JOB_COLUMNS)
    op.execute(
        f"""
        CREATE FUNCTION protect_print_job() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF to_jsonb(NEW) - ARRAY[{columns}] <> to_jsonb(OLD) - ARRAY[{columns}] THEN
                RAISE EXCEPTION '{JOBS} authorization columns are immutable';
            END IF;
            IF OLD.outcome IS NOT NULL THEN
                RAISE EXCEPTION 'The print outcome is already recorded';
            END IF;
            IF OLD.output_released_at IS NOT NULL
               AND NEW.output_released_at IS DISTINCT FROM OLD.output_released_at THEN
                RAISE EXCEPTION 'The print output can be released only once';
            END IF;
            RETURN NEW;
        END $$
        """
    )
    op.execute(
        f"CREATE TRIGGER {JOBS}_protected BEFORE UPDATE ON {JOBS} "
        "FOR EACH ROW EXECUTE FUNCTION protect_print_job()"
    )
    for table, events in ((JOBS, "DELETE OR TRUNCATE"), (VERIFICATIONS, "UPDATE OR DELETE OR TRUNCATE")):
        op.execute(
            f"CREATE TRIGGER {table}_append_only BEFORE {events} ON {table} "
            "FOR EACH STATEMENT EXECUTE FUNCTION reject_append_only_change()"
        )

    # A quarantined range stays quarantined.
    op.execute(
        """
        CREATE FUNCTION keep_serials_void() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF OLD.allocation_status = 'VOID' AND NEW.allocation_status <> 'VOID' THEN
                RAISE EXCEPTION 'A quarantined serial range cannot be released';
            END IF;
            RETURN NEW;
        END $$
        """
    )
    op.execute(
        "CREATE TRIGGER serial_assignment_ledger_stays_void BEFORE UPDATE "
        "ON serial_assignment_ledger FOR EACH ROW EXECUTE FUNCTION keep_serials_void()"
    )

    # A template version used by a print job may only be switched on or off.
    op.execute(
        f"""
        CREATE FUNCTION protect_used_template() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF EXISTS (SELECT 1 FROM {JOBS} WHERE template_id = OLD.id)
               AND (TG_OP = 'DELETE' OR to_jsonb(NEW) - 'active' <> to_jsonb(OLD) - 'active') THEN
                RAISE EXCEPTION 'This template version has been used and cannot change';
            END IF;
            RETURN COALESCE(NEW, OLD);
        END $$
        """
    )
    op.execute(
        "CREATE TRIGGER cheque_print_templates_used BEFORE UPDATE OR DELETE "
        "ON cheque_print_templates FOR EACH ROW EXECUTE FUNCTION protect_used_template()"
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER cheque_print_templates_used ON cheque_print_templates")
    op.execute("DROP FUNCTION protect_used_template()")
    op.execute("DROP TRIGGER serial_assignment_ledger_stays_void ON serial_assignment_ledger")
    op.execute("DROP FUNCTION keep_serials_void()")
    op.drop_table(BOOKS)
    op.drop_table(VERIFICATIONS)
    op.drop_table(JOBS)
    op.execute("DROP FUNCTION protect_print_job()")
    op.execute("DROP SEQUENCE print_job_no_seq")
