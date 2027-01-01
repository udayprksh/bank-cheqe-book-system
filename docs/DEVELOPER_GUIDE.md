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
| `print_jobs` | Print job, print count, Pass or Cancel | Yes | Yes | Yes | No |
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

Serials issued (empty until a first print):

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

## Sessions and account lockout

| Rule | Default | Setting |
|---|---|---|
| Session ends after this long with no requests | 30 minutes | `SESSION_IDLE_MINUTES` |
| Session ends this long after sign-in, even if active | 8 hours | `SESSION_MAX_HOURS` |
| Account locks after this many wrong passwords in a row | 5 | `MAX_FAILED_LOGINS` |

A successful sign-in resets the wrong-password count. A `LOCKED` account stays locked until someone
unlocks it, and its open sessions stop working. These defaults are decisions P2 and P3 in
`DECISION_LOG.md`, to be replaced by the bank's own standards when supplied.

Unlock (also resets the count):

```bash
docker compose exec backend python -m app.cli set-status branch1 ACTIVE
```

### Change the values (Docker, development)

Setting them in `.env` alone does **nothing** here: `docker-compose.yml` does not pass them to the
backend.

1. In `docker-compose.yml`, add these lines under `x-app-environment`, indented like the others:

```yaml
  SESSION_IDLE_MINUTES: ${SESSION_IDLE_MINUTES:-30}
  SESSION_MAX_HOURS: ${SESSION_MAX_HOURS:-8}
  MAX_FAILED_LOGINS: ${MAX_FAILED_LOGINS:-5}
```

2. In `.env`, set the values you want. For one hour of inactivity:

```
SESSION_IDLE_MINUTES=60
```

3. Recreate the backend:

```bash
docker compose up -d --wait backend
```

4. Check what the backend received:

```bash
docker compose exec backend python -c "from app.config import get_settings as g; s=g(); print(s.session_idle_minutes, s.session_max_hours, s.max_failed_logins)"
```

For a session that ends one hour after sign-in whatever the activity, set `SESSION_MAX_HOURS=1`.
Both session settings are whole numbers.

### Other ways of running

- **Backend run by hand** (`uvicorn`, see `README.md`): put the values in `.env` and restart it.
  `pytest` reads the same `.env`, so remove them before running tests.
- **Production:** set them in `deployment/production/.env`, which already lists all three, then run
  the start command in `DEPLOYMENT.md`.

New session limits also apply to people already signed in. Raising `MAX_FAILED_LOGINS` does not unlock
a locked account.

## Setting up real cheque printing

What the bank must supply is in `BANK_REQUIREMENTS_FOR_PRINTING.md`. No screen edits these values,
and the application account can only read the print tables. Make changes as the database owner,
through a new migration, so every environment gets the same values.

### Where each value goes

| Value | Table | Fields |
|---|---|---|
| Stationery reference | `cheque_print_templates` | `approved_stationery_profile` |
| Sheet size and direction | `cheque_print_templates` | `sheet_width_mm`, `sheet_height_mm`, `orientation` |
| Start of each of the three cheques | `cheque_print_templates` | `leaf_regions_json` |
| Position of each printed field, including the MICR line | `cheque_print_templates` | `field_coordinates_json` |
| Print scale setting | `cheque_print_templates` | `scaling_profile` |
| Sign-off | `cheque_print_templates` | `approved_by`, `approved_at`, `calibration_status` |
| Account and transaction codes, per account type | `cheque_print_code_mappings` | `account_type`, `account_code`, `transaction_code`, `effective_from`, `effective_to`, `active`, `approved_by`, `approved_at` |
| Branch address and MICR code | `branches` | `address_line1`, `address_line2`, `city`, `district`, `state`, `pin_code`, `micr_code` (load with `app.cli load-branches`) |
| Starting cheque numbers | `serial_sequence_controls` | `last_allocated_serial`, `next_serial` for `SB` and `CA_FAMILY`; `serial_format` |

Rules the database enforces:

- `CALIBRATED` needs every template field above filled in.
- A template version used by a print job cannot be edited or deleted. Add a new version, switch the
  old one off (`active`) and the new one on.
- Only one template, and one code mapping per account type, can be active.
- `next_serial` is at least 101, equals `last_allocated_serial + 1` and never goes backwards. Check
  the bank's starting numbers before setting them.

### Not built yet

Filling these tables is not enough on its own:

- Printing does not read `leaf_regions_json` or `field_coordinates_json`. Positions are fixed in
  `frontend/src/app/styles.css`, taken from a scan. The two JSON layouts still have to be defined.
- The MICR line (E-13B or the bank's font, symbols, leading zeros) is not implemented. Values print
  in an ordinary font.
- Production output is switched off in code (`PRODUCTION_OUTPUT_ENABLED`) until Bank Operations
  approves.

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
