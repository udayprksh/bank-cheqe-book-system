"""Create the database accounts, then migrate: python -m app.db_setup

Safe to run again. It changes accounts, ownership and permissions, never records.
"""

from pathlib import Path

from alembic import command
from alembic.config import Config
from psycopg import sql
from sqlalchemy import create_engine

from app.config import get_settings

ALEMBIC_INI = Path(__file__).resolve().parents[1] / "alembic.ini"
RESTRICTED = "LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS NOINHERIT"

# Tables, sequences and functions in "public" that the owner does not yet own.
NOT_OWNED = """
SELECT format('ALTER %%s %%s OWNER TO %%I', kind, name, %(owner)s::text) FROM (
    SELECT 'TABLE' AS kind, c.oid::regclass::text AS name, c.relowner AS owner, 1 AS step
      FROM pg_class c
     WHERE c.relnamespace = 'public'::regnamespace AND c.relkind IN ('r', 'p')
    UNION ALL
    -- A sequence belonging to a column follows its table.
    SELECT 'SEQUENCE', c.oid::regclass::text, c.relowner, 2
      FROM pg_class c
     WHERE c.relnamespace = 'public'::regnamespace AND c.relkind = 'S'
       AND NOT EXISTS (SELECT 1 FROM pg_depend d
                        WHERE d.objid = c.oid AND d.deptype IN ('a', 'i'))
    UNION ALL
    SELECT 'FUNCTION', p.oid::regprocedure::text, p.proowner, 3
      FROM pg_proc p
     WHERE p.pronamespace = 'public'::regnamespace
       AND NOT EXISTS (SELECT 1 FROM pg_depend d WHERE d.objid = p.oid AND d.deptype = 'e')
) AS object
WHERE owner <> %(owner)s::regrole
ORDER BY step
"""


def create_accounts() -> None:
    settings = get_settings()
    admin, owner, app = (
        settings.postgres_user,
        settings.postgres_owner_user,
        settings.postgres_app_user,
    )
    # Fail before changing anything if a password is missing or two accounts are one.
    urls = (settings.admin_database_url, settings.owner_database_url, settings.database_url)
    if len({url.username for url in urls}) != 3:
        raise RuntimeError("The administrator, owner and application accounts must all differ")

    engine = create_engine(settings.admin_database_url)
    with engine.begin() as connection:
        cursor = connection.connection.cursor()
        for role, password in (
            (owner, settings.postgres_owner_password),
            (app, settings.postgres_app_password),
        ):
            cursor.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", [role])
            verb = "ALTER" if cursor.fetchone() else "CREATE"
            cursor.execute(
                sql.SQL("{} ROLE {} " + RESTRICTED + " PASSWORD {}").format(
                    sql.SQL(verb), sql.Identifier(role), sql.Literal(password.get_secret_value())
                )
            )
        names = {
            "db": sql.Identifier(settings.postgres_db),
            "owner": sql.Identifier(owner),
            "app": sql.Identifier(app),
        }
        for statement in (
            # The application account must never be able to act as the owner.
            "REVOKE {owner} FROM {app}",
            "ALTER DATABASE {db} OWNER TO {owner}",
            "REVOKE CREATE, TEMPORARY ON DATABASE {db} FROM PUBLIC",
            "GRANT CONNECT ON DATABASE {db} TO {app}",
            "ALTER SCHEMA public OWNER TO {owner}",
        ):
            cursor.execute(sql.SQL(statement).format(**names))
        cursor.execute(NOT_OWNED, {"owner": owner})
        for (statement,) in cursor.fetchall():
            cursor.execute(statement)
    engine.dispose()
    print(f"Accounts ready. Administrator: {admin}; owner: {owner}; application: {app}")


def main() -> None:
    create_accounts()
    command.upgrade(Config(ALEMBIC_INI), "head")


if __name__ == "__main__":
    main()
