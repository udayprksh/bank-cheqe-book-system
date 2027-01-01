"""No print job without the branch MICR code from Branch Master.

Revision ID: 0013
Revises: 0012
"""

from alembic import op

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE FUNCTION require_branch_micr() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF btrim(coalesce(NEW.branch_micr_code_snapshot, '')) = '' OR NOT EXISTS (
                SELECT 1 FROM cheque_book_requests r JOIN branches b ON b.id = r.branch_id
                 WHERE r.id = NEW.request_id AND b.micr_code = NEW.branch_micr_code_snapshot) THEN
                RAISE EXCEPTION 'A print job needs the MICR code of the branch';
            END IF;
            RETURN NEW;
        END $$
        """
    )
    op.execute(
        "CREATE TRIGGER print_jobs_need_micr BEFORE INSERT "
        "ON print_jobs FOR EACH ROW EXECUTE FUNCTION require_branch_micr()"
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER print_jobs_need_micr ON print_jobs")
    op.execute("DROP FUNCTION require_branch_micr()")
