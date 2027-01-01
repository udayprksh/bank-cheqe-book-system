"""A request's cheque details are fixed once serials are allocated to it.

Revision ID: 0010
Revises: 0009
"""

from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE FUNCTION freeze_allocated_request() RETURNS trigger LANGUAGE plpgsql AS $$
        DECLARE
            fixed text;
        BEGIN
            IF EXISTS (SELECT 1 FROM serial_assignment_ledger WHERE request_id = OLD.id) THEN
                FOREACH fixed IN ARRAY ARRAY['request_no', 'branch_id', 'customer_name',
                    'encrypted_account_no', 'account_no_hash', 'account_last4', 'account_type',
                    'book_count', 'leaves_per_book']
                LOOP
                    IF to_jsonb(NEW) -> fixed IS DISTINCT FROM to_jsonb(OLD) -> fixed THEN
                        RAISE EXCEPTION 'Request column % is fixed once serials are allocated', fixed;
                    END IF;
                END LOOP;
            END IF;
            RETURN NEW;
        END $$
        """
    )
    op.execute(
        "CREATE TRIGGER cheque_book_requests_frozen BEFORE UPDATE "
        "ON cheque_book_requests FOR EACH ROW EXECUTE FUNCTION freeze_allocated_request()"
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER cheque_book_requests_frozen ON cheque_book_requests")
    op.execute("DROP FUNCTION freeze_allocated_request()")
