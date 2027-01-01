"""A job may be printed again until Pass or Cancel sets its outcome.

Revision ID: 0015
Revises: 0014
"""

from alembic import op

revision = "0015"
down_revision = "0014"
branch_labels = None
depends_on = None

# Everything else is written when the serials are assigned and never changed afterwards.
MUTABLE = (
    "output_released_at",
    "outcome",
    "outcome_recorded_at",
    "printed_by",
    "sheets_printed",
    "print_location",
    "stationery_batch_ref",
    "outcome_remarks",
)


def _protect(mutable: tuple[str, ...], extra: str = "") -> None:
    columns = ", ".join(f"'{name}'" for name in mutable)
    op.execute(
        f"""
        CREATE OR REPLACE FUNCTION protect_print_job() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF to_jsonb(NEW) - ARRAY[{columns}] <> to_jsonb(OLD) - ARRAY[{columns}] THEN
                RAISE EXCEPTION 'print_jobs authorization columns are immutable';
            END IF;
            IF OLD.outcome IS NOT NULL THEN
                RAISE EXCEPTION 'The print outcome is already recorded';
            END IF;
            IF OLD.output_released_at IS NOT NULL
               AND NEW.output_released_at IS DISTINCT FROM OLD.output_released_at THEN
                RAISE EXCEPTION 'The first print time cannot change';
            END IF;{extra}
            RETURN NEW;
        END $$
        """
    )


def upgrade() -> None:
    op.drop_constraint(op.f("ck_print_jobs_one_attempt"), "print_jobs")
    op.create_check_constraint(op.f("ck_print_jobs_attempts"), "print_jobs", "print_attempt_count >= 1")
    _protect(
        (*MUTABLE, "print_attempt_count"),
        """
            IF NEW.print_attempt_count < OLD.print_attempt_count THEN
                RAISE EXCEPTION 'The print count cannot go down';
            END IF;""",
    )


def downgrade() -> None:
    # Fails, changing nothing, once any job has been printed twice.
    op.drop_constraint(op.f("ck_print_jobs_attempts"), "print_jobs")
    op.create_check_constraint(op.f("ck_print_jobs_one_attempt"), "print_jobs", "print_attempt_count = 1")
    _protect(MUTABLE)
