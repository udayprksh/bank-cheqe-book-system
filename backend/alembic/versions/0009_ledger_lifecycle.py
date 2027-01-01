"""Ledger rows match their request and their status only moves forward.

Revision ID: 0009
Revises: 0008
"""

from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE FUNCTION check_new_serial_assignment() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF NEW.allocation_status <> 'ALLOCATED' THEN
                RAISE EXCEPTION 'A new ledger row starts as ALLOCATED';
            END IF;
            IF NOT EXISTS (SELECT 1 FROM cheque_book_requests r
                            WHERE r.id = NEW.request_id AND r.branch_id = NEW.branch_id
                              AND r.account_type = NEW.account_type) THEN
                RAISE EXCEPTION 'The ledger branch and account type must match the request';
            END IF;
            RETURN NEW;
        END $$
        """
    )
    op.execute(
        """
        CREATE FUNCTION check_serial_lifecycle() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF NEW.allocation_status <> OLD.allocation_status AND NOT (
                (OLD.allocation_status = 'ALLOCATED' AND NEW.allocation_status IN ('PRINTED', 'VOID'))
                OR (OLD.allocation_status = 'PRINTED' AND NEW.allocation_status IN ('VERIFIED', 'VOID'))
                OR (OLD.allocation_status = 'VERIFIED' AND NEW.allocation_status = 'DISPATCHED')
                OR (OLD.allocation_status = 'DISPATCHED' AND NEW.allocation_status = 'RECEIVED')
            ) THEN
                RAISE EXCEPTION 'A serial range cannot go from % to %',
                    OLD.allocation_status, NEW.allocation_status;
            END IF;
            RETURN NEW;
        END $$
        """
    )
    op.execute(
        "CREATE TRIGGER serial_assignment_ledger_matches_request BEFORE INSERT "
        "ON serial_assignment_ledger FOR EACH ROW EXECUTE FUNCTION check_new_serial_assignment()"
    )
    op.execute(
        "CREATE TRIGGER serial_assignment_ledger_forward_only BEFORE UPDATE "
        "ON serial_assignment_ledger FOR EACH ROW EXECUTE FUNCTION check_serial_lifecycle()"
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER serial_assignment_ledger_forward_only ON serial_assignment_ledger")
    op.execute("DROP FUNCTION check_serial_lifecycle()")
    op.execute("DROP TRIGGER serial_assignment_ledger_matches_request ON serial_assignment_ledger")
    op.execute("DROP FUNCTION check_new_serial_assignment()")
