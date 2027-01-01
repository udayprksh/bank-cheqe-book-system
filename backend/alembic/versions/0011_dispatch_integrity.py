"""A dispatch item must agree with its dispatch, book and ledger row.

Revision ID: 0011
Revises: 0010
"""

from alembic import op

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE FUNCTION check_dispatch_item() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF NOT EXISTS (
                SELECT 1 FROM cheque_books b
                  JOIN serial_assignment_ledger l ON l.id = b.serial_assignment_id
                  JOIN dispatches d ON d.id = b.dispatch_id
                  JOIN print_verifications v ON v.id = b.verification_id
                 WHERE b.id = NEW.cheque_book_id
                   AND b.dispatch_id = NEW.dispatch_id
                   AND b.book_status = 'VERIFIED'
                   AND v.outcome = 'PASS'
                   AND d.status = 'PREPARED'
                   AND d.branch_id = l.branch_id
                   AND l.id = NEW.serial_assignment_id
                   AND l.serial_start = NEW.serial_start_snapshot
                   AND l.serial_end = NEW.serial_end_snapshot
            ) THEN
                RAISE EXCEPTION
                    'A dispatch item must match a verified book, its ledger row and its branch';
            END IF;
            RETURN NEW;
        END $$
        """
    )
    op.execute(
        "CREATE TRIGGER dispatch_items_consistent BEFORE INSERT "
        "ON dispatch_items FOR EACH ROW EXECUTE FUNCTION check_dispatch_item()"
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER dispatch_items_consistent ON dispatch_items")
    op.execute("DROP FUNCTION check_dispatch_item()")
