# Developer Guide: Local Database

For developers only. Covers the local development database, not production.

PostgreSQL 16 runs in Docker (service `db`). Run commands from the project root.

## Start and check

```bash
docker compose up -d --wait db
```

```bash
docker compose ps db
```

## Open a database prompt

```bash
docker compose exec db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
```

## Connect with a graphical tool

DBeaver, TablePlus, pgAdmin or similar. Values are the defaults in `.env`; if yours differ, use `.env`.

| Setting | Value |
|---|---|
| Host | `127.0.0.1` |
| Port | `5433` (`POSTGRES_PORT`) |
| Database | `bank_cheque` (`POSTGRES_DB`) |
| User | `cheque_app` (`POSTGRES_USER`) |
| Password | `POSTGRES_PASSWORD` in `.env` |

Never write the password or encryption keys into a file that is in Git.

## psql commands

| Command | Shows |
|---|---|
| `\dt` | All tables |
| `\d <table>` | A table's columns, constraints and triggers |
| `\x` | Toggle one-field-per-line output |
| `\q` | Quit |

## Useful queries

Requests:

```sql
select request_no, status, account_type, book_count, leaves_per_book
from cheque_book_requests order by id;
```

Serial counters:

```sql
select sequence_group, next_serial, active from serial_sequence_controls;
```

Serials issued (empty until a Print Once):

```sql
select * from serial_assignment_ledger;
```

Print jobs and dispatches:

```sql
select * from print_jobs;
select * from dispatches;
```

Latest audit events:

```sql
select * from audit_events order by id desc limit 10;
```

Migration version:

```sql
select version_num from alembic_version;
```

## Rules

- **Read only.** The app's account owns the database, so a manual change can bypass business rules and
  audit history. Change data through the application.
- Account numbers are stored encrypted.
- Use made-up data only.
- Change the schema only with an Alembic migration (commands in `../CLAUDE.md`).
- `docker compose down` keeps the data. `docker compose down -v` **deletes it**.
- Automated tests use a separate `bank_cheque_test` database. `pytest` empties it, not your development data.
