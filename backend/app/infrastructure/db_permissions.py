"""What the application account may do. Applied after every migration run.

A table that is not listed here gets no access, so a new table must be added deliberately.
Nothing here grants ownership, so the account cannot alter a table or disable a trigger.
"""

from sqlalchemy import Connection, text

READ = "SELECT"
APPEND = "SELECT, INSERT"
CHANGE = "SELECT, INSERT, UPDATE"

TABLES = {
    "alembic_version": READ,
    "roles": READ,
    "cheque_book_products": READ,
    "cheque_print_templates": READ,
    "cheque_print_code_mappings": READ,
    "audit_events": APPEND,
    "request_history": APPEND,
    "print_verifications": APPEND,
    "dispatch_items": APPEND,
    "dispatch_slips": APPEND,
    "branches": CHANGE,
    "users": CHANGE,
    "cheque_book_requests": CHANGE,
    "print_jobs": CHANGE,
    "cheque_books": CHANGE,
    "dispatches": CHANGE,
    "user_sessions": "SELECT, INSERT, UPDATE, DELETE",
    "serial_sequence_controls": "SELECT, UPDATE",
    # Only the lifecycle status of a ledger row can be written again.
    "serial_assignment_ledger": "SELECT, INSERT, UPDATE (allocation_status)",
}


def grant_runtime_permissions(connection: Connection, role: str) -> None:
    quote = connection.dialect.identifier_preparer.quote
    name = quote(role)
    exists = connection.execute(
        text("SELECT 1 FROM pg_roles WHERE rolname = :role"), {"role": role}
    ).scalar()
    if not exists:
        raise RuntimeError("The application account does not exist: run python -m app.db_setup")
    present = set(
        connection.execute(
            text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
        ).scalars()
    )
    statements = [
        f"REVOKE ALL ON ALL TABLES IN SCHEMA public FROM {name}",
        f"REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM {name}",
        "REVOKE CREATE ON SCHEMA public FROM PUBLIC",
        f"GRANT USAGE ON SCHEMA public TO {name}",
        f"GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO {name}",
        *(
            f"GRANT {rights} ON {quote(table)} TO {name}"
            for table, rights in TABLES.items()
            if table in present
        ),
    ]
    for statement in statements:
        connection.exec_driver_sql(statement)
