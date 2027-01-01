# Deployment Guide

A single server running Docker Compose. Nothing has been deployed anywhere. Deploy only with explicit
authorization, and read `PRODUCTION_READINESS.md` first: it lists what is not ready.

**Production cheque printing is disabled in the code.** The first print is refused when `APP_ENV=production`,
so no serial can be consumed. Requests, review, master data and audit work; printing, verification,
dispatch and receipt have nothing to act on until printing is approved and enabled by a code change.

## What runs

| Service | Role |
|---|---|
| `web` | nginx: HTTPS, the built screens, forwards `/api`. The only published ports (443, and 80 which redirects) |
| `backend` | FastAPI, not published |
| `migrate` | Creates the database accounts, applies migrations, then exits |
| `db` | PostgreSQL 16, not published |

## Requirements

A Linux server with Docker and Compose, a DNS name, and a TLS certificate and key from the bank. Network
access should be limited to branches and Head Office.

## First deployment

All commands run from the repository root on the server.

1. Check out the approved release.
2. Create the settings file and protect it:

```bash
cp deployment/production/.env.example deployment/production/.env && chmod 600 deployment/production/.env
```

3. Fill it in, with a different password for each of the three database accounts: administrator, owner
   and application (`openssl rand -hex 24`). The backend receives only the application password. Each key is the output of `openssl rand -base64 32`. Store a copy of both keys in the
   bank's secret store, apart from the database backups. **A lost key means stored account numbers
   cannot be read; there is no key rotation.**
4. Put `server.crt` (with its chain) and `server.key` in the folder named by `TLS_CERT_DIR`.
5. Start:

```bash
docker compose -f deployment/production/compose.yml --env-file deployment/production/.env up -d --build --wait
```

6. Load the branches. The CSV needs these columns, with `active` as `yes` or `no`:
   `branch_code,branch_name,address_line1,address_line2,city,district,state,pin_code,micr_code,active`

```bash
docker compose -f deployment/production/compose.yml --env-file deployment/production/.env exec -T backend python -m app.cli load-branches - < branches.csv
```

7. Create users. Each command asks for a password.

```bash
docker compose -f deployment/production/compose.yml --env-file deployment/production/.env exec backend python -m app.cli create-user jdoe "J Doe" ADMIN
```

```bash
docker compose -f deployment/production/compose.yml --env-file deployment/production/.env exec backend python -m app.cli create-user bsmith "B Smith" BRANCH --branch BR001
```

8. Check `https://<name>/api/v1/health/db` answers `{"status":"ok"}`, and sign in.

Do not run `seed-demo`; it is refused in production.

## Operations

- **Unlock or disable a user:** `... exec backend python -m app.cli set-status <user> ACTIVE|INACTIVE|LOCKED`.
- **Change a branch:** edit the CSV and run `load-branches` again. Nothing is deleted.
- **Logs:** `docker compose -f deployment/production/compose.yml --env-file deployment/production/.env logs -f`.
  Kept as 10 files of 20 MB per service.
- **There is no password change or reset.** See the readiness checklist.

- **Change a database password** (owner or application): edit `.env` and run the `up -d --wait` command.
  The administrator password is changed in PostgreSQL first, then in `.env`.

## Backup

Run daily from the scheduler, to storage off the server:

```bash
deployment/production/backup.sh /path/to/backups
```

It writes one `pg_dump` file and checks that it can be listed. The file holds customer names and encrypted
account numbers: protect it. It does not hold the keys or `.env`.

## Restore

> **A restore loses everything done after the backup. If serials were printed after it, the counters go
> back behind them, and using them again would duplicate cheque numbers.** The application cannot move a
> counter forward (decision D7). A request printed after the backup also looks unprinted again.

```bash
deployment/production/restore.sh /path/to/backups/cheque-<time>.dump /path/to/backups
```

Restore onto a server where the stack has been started once, so that the database accounts exist.
The script asks for confirmation, saves the current database first, restores, **pauses both serial
sequences**, ends all sessions, records `DATABASE_RESTORED` in the audit history and restarts.

Before resuming a sequence:
1. Compare Global Serial Control history with the physical cheque books and the print-room register.
2. If any serial was used after the backup, **do not resume.** The bank must decide the correction, which
   needs an approved change.

Test a restore on a separate server before go-live and at intervals afterwards.

## Update

1. Back up.
2. Check out the new approved release.
3. Run the `up -d --build --wait` command from step 5. Migrations run first.

## Roll back

- **No new migration in the release:** check out the previous release and run the same command.
- **With a migration:** do not run `alembic downgrade`; it drops tables and their records. Fix forward.
  Restoring the pre-update backup is a last resort and carries the warning above.
