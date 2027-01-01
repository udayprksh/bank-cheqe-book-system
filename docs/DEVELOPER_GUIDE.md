# Developer Guide

For developers only. Covers the local development database and logs, not production.

PostgreSQL 16 runs in Docker (service `db`). Run commands from the project root.

## Start and check

```bash
docker compose up -d --wait db
```

```bash
docker compose ps db
```

## Open a database prompt

Read only, as the application account:

```bash
docker compose exec -e PGOPTIONS="-c default_transaction_read_only=on" db sh -c 'psql -U cheque_runtime -d "$POSTGRES_DB"'
```

## Connect with a graphical tool

DBeaver, TablePlus, pgAdmin or similar. Values are the defaults in `.env`; if yours differ, use `.env`.

| Setting | Value |
|---|---|
| Host | `127.0.0.1` |
| Port | `5433` (`POSTGRES_PORT`) |
| Database | `bank_cheque` (`POSTGRES_DB`) |
| User | `cheque_runtime` (`POSTGRES_APP_USER`) |
| Password | `POSTGRES_APP_PASSWORD` in `.env` |

Never write the password or encryption keys into a file that is in Git.

## psql commands

| Command | Shows |
|---|---|
| `\dt` | All tables |
| `\d <table>` | A table's columns, constraints and triggers |
| `\x` | Toggle one-field-per-line output |
| `\q` | Quit |

## Tables

Database `bank_cheque`, schema `public`. At the prompt, `\dt` lists the tables and `\d <table>` shows one.

Rights of the application account, `cheque_runtime`. Read = `SELECT`, Add = `INSERT`, Change = `UPDATE`.

| Table | Holds | Read | Add | Change | Delete |
|---|---|---|---|---|---|
| `users` | Logins and roles | Yes | Yes | Yes | No |
| `roles` | `BRANCH`, `ADMIN` | Yes | No | No | No |
| `user_sessions` | Signed-in sessions | Yes | Yes | Yes | Yes |
| `branches` | Branch Master | Yes | Yes | Yes | No |
| `cheque_book_products` | Account types and leaf counts | Yes | No | No | No |
| `cheque_book_requests` | Requests | Yes | Yes | Yes | No |
| `request_history` | Status changes | Yes | Yes | No | No |
| `serial_sequence_controls` | Next serial of `SB` and `CA_FAMILY` | Yes | No | Yes | No |
| `serial_assignment_ledger` | Serial range of each book | Yes | Yes | Status only | No |
| `print_jobs` | Print Once and its outcome | Yes | Yes | Yes | No |
| `print_verifications` | PASS or FAIL | Yes | Yes | No | No |
| `cheque_books` | Status of each physical book | Yes | Yes | Yes | No |
| `dispatches` | Parcels | Yes | Yes | Yes | No |
| `dispatch_items` | Books in a parcel | Yes | Yes | No | No |
| `dispatch_slips` | Printed slip copies | Yes | Yes | No | No |
| `cheque_print_templates` | Print layout versions | Yes | No | No | No |
| `cheque_print_code_mappings` | Bank account and transaction codes | Yes | No | No | No |
| `audit_events` | Audit trail | Yes | Yes | No | No |
| `alembic_version` | Migration version | Yes | No | No | No |

Triggers limit some of these further, for example a status can only move forward
(`DATABASE_REVIEW.md` section 9). Names ending `_seq` are number counters, not tables.

## Database users

| Account | Used by | Can | Cannot |
|---|---|---|---|
| `cheque_runtime` | The running application; you, for looking | The table above | Create, alter or drop anything; disable triggers; create users |
| `cheque_owner` | Migrations | Create and change tables and triggers; all data in them, subject to triggers | Create users or databases |
| `cheque_app` | Account setup, backup, restore | Everything (superuser) | Nothing is blocked by permissions |

Passwords are in `.env`. The rights are set in `backend/app/infrastructure/db_permissions.py`.

These are **database** accounts. Application logins (`admin`, `branch1`, `branch2`) are rows in `users`,
with the role `ADMIN` or `BRANCH`:

```sql
select username, role_code, branch_id, status from users order by id;
```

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

- **Read only.** A manual change can bypass business rules and audit history. Change data through the
  application.
- Account numbers are stored encrypted.
- Use made-up data only.
- Change the schema only with an Alembic migration (commands in `../CLAUDE.md`). A new table also needs
  an entry in `backend/app/infrastructure/db_permissions.py`.
- `docker compose down` keeps the data. `docker compose down -v` **deletes it**.
- Automated tests use a separate `bank_cheque_test` database. `pytest` empties it, not your development data.

## Logs

The application logs to Docker. Ctrl+C stops following; the app keeps running.

All services:

```bash
docker compose logs -f --tail 100
```

One service: `backend` (API), `frontend` (screens' dev server) or `db` (PostgreSQL):

```bash
docker compose logs -f --tail 100 backend
```

Errors from the last hour. This shows matching lines only; use the command above for a full trace.

```bash
docker compose logs --since 1h backend | grep -E "ERROR|WARNING|Traceback| 500 "
```

Service status:

```bash
docker compose ps
```

Docker Desktop shows the same logs under **Containers**, `bank-cheque`.

## Trace a problem seen on a screen

1. Open the browser's developer tools (Cmd+Option+I on a Mac).
2. Check **Console** for screen errors.
3. In **Network**, click the failed request. An error response holds `code`, `message` and `request_id`.
4. Find it in the backend log, replacing `REQUEST_ID`:

```bash
docker compose logs backend | grep REQUEST_ID
```

Check logs for customer details before sharing them.
