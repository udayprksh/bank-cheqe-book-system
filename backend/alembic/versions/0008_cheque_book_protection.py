"""Cheque books: permanent records, forward-only status and fixed references.

Revision ID: 0008
Revises: 0007
"""

from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE FUNCTION protect_cheque_book() RETURNS trigger LANGUAGE plpgsql AS $$
        DECLARE
            fixed text;
        BEGIN
            IF TG_OP = 'INSERT' THEN
                IF NEW.book_status <> 'AUTHORIZED' OR NEW.verification_id IS NOT NULL
                   OR NEW.dispatch_id IS NOT NULL OR NEW.received_at IS NOT NULL THEN
                    RAISE EXCEPTION 'A new cheque book starts as AUTHORIZED';
                END IF;
                IF NOT EXISTS (SELECT 1 FROM serial_assignment_ledger
                                WHERE id = NEW.serial_assignment_id AND request_id = NEW.request_id)
                   OR NOT EXISTS (SELECT 1 FROM print_jobs
                                   WHERE id = NEW.print_job_id AND request_id = NEW.request_id) THEN
                    RAISE EXCEPTION 'The cheque book, serials and print job must be one request';
                END IF;
                RETURN NEW;
            END IF;

            FOREACH fixed IN ARRAY ARRAY['id', 'request_id', 'serial_assignment_id', 'print_job_id']
            LOOP
                IF to_jsonb(NEW) -> fixed IS DISTINCT FROM to_jsonb(OLD) -> fixed THEN
                    RAISE EXCEPTION 'cheque_books column % cannot change', fixed;
                END IF;
            END LOOP;
            -- Set once, never replaced or cleared.
            FOREACH fixed IN ARRAY ARRAY['verification_id', 'dispatch_id', 'received_at']
            LOOP
                IF to_jsonb(OLD) ->> fixed IS NOT NULL
                   AND to_jsonb(NEW) -> fixed IS DISTINCT FROM to_jsonb(OLD) -> fixed THEN
                    RAISE EXCEPTION 'cheque_books column % cannot change once set', fixed;
                END IF;
            END LOOP;

            IF NEW.book_status <> OLD.book_status AND NOT (
                (OLD.book_status = 'AUTHORIZED' AND NEW.book_status IN ('PRINTED', 'EXCEPTION'))
                OR (OLD.book_status = 'PRINTED' AND NEW.book_status IN ('VERIFIED', 'EXCEPTION'))
                OR (OLD.book_status = 'VERIFIED' AND NEW.book_status = 'DISPATCHED')
                OR (OLD.book_status = 'DISPATCHED' AND NEW.book_status = 'RECEIVED')
            ) THEN
                RAISE EXCEPTION 'A cheque book cannot go from % to %',
                    OLD.book_status, NEW.book_status;
            END IF;
            IF NEW.verification_id IS NOT NULL AND NOT EXISTS (
                SELECT 1 FROM print_verifications
                 WHERE id = NEW.verification_id AND print_job_id = NEW.print_job_id) THEN
                RAISE EXCEPTION 'The verification belongs to another print job';
            END IF;
            IF NEW.book_status IN ('VERIFIED', 'DISPATCHED', 'RECEIVED') AND NOT EXISTS (
                SELECT 1 FROM print_verifications
                 WHERE id = NEW.verification_id AND outcome = 'PASS') THEN
                RAISE EXCEPTION 'A cheque book needs a passed verification';
            END IF;
            IF OLD.dispatch_id IS NULL AND NEW.dispatch_id IS NOT NULL AND NOT EXISTS (
                SELECT 1 FROM dispatches d
                  JOIN serial_assignment_ledger l ON l.branch_id = d.branch_id
                 WHERE d.id = NEW.dispatch_id AND d.status = 'PREPARED'
                   AND l.id = NEW.serial_assignment_id AND NEW.book_status = 'VERIFIED') THEN
                RAISE EXCEPTION
                    'Only a verified book joins a prepared dispatch of its own branch';
            END IF;
            IF NEW.book_status IN ('DISPATCHED', 'RECEIVED')
               AND NEW.book_status <> OLD.book_status AND NOT EXISTS (
                SELECT 1 FROM dispatches WHERE id = NEW.dispatch_id AND status = NEW.book_status) THEN
                RAISE EXCEPTION 'The book status does not match its dispatch';
            END IF;
            RETURN NEW;
        END $$
        """
    )
    op.execute(
        "CREATE TRIGGER cheque_books_protected BEFORE INSERT OR UPDATE "
        "ON cheque_books FOR EACH ROW EXECUTE FUNCTION protect_cheque_book()"
    )
    op.execute(
        "CREATE TRIGGER cheque_books_no_delete BEFORE DELETE OR TRUNCATE "
        "ON cheque_books FOR EACH STATEMENT EXECUTE FUNCTION reject_append_only_change()"
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER cheque_books_no_delete ON cheque_books")
    op.execute("DROP TRIGGER cheque_books_protected ON cheque_books")
    op.execute("DROP FUNCTION protect_cheque_book()")
