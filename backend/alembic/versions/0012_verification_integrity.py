"""A verification names the request of its own print job.

Revision ID: 0012
Revises: 0011
"""

from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE FUNCTION check_print_verification() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF NOT EXISTS (SELECT 1 FROM print_jobs
                            WHERE id = NEW.print_job_id AND request_id = NEW.request_id) THEN
                RAISE EXCEPTION 'The verification request does not match the print job';
            END IF;
            RETURN NEW;
        END $$
        """
    )
    op.execute(
        "CREATE TRIGGER print_verifications_consistent BEFORE INSERT "
        "ON print_verifications FOR EACH ROW EXECUTE FUNCTION check_print_verification()"
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER print_verifications_consistent ON print_verifications")
    op.execute("DROP FUNCTION check_print_verification()")
