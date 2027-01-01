# Bank Cheque Book Request & Central Printing System

Branches request cheque books; Head Office reviews, prints, verifies and dispatches them.
All ten development phases are built. Production printing is disabled and the system is not ready for
production: see `docs/PRODUCTION_READINESS.md`. Progress is in `docs/DEVELOPMENT_PROGRESS.md`.

## Requirements

Docker Desktop. To run outside Docker or run tests: Python 3.13 and Node 24.

## First-time setup

```bash
cp .env.example .env
```

Set the three database passwords, `ACCOUNT_ENCRYPTION_KEY` and `ACCOUNT_HASH_KEY` in `.env` before
starting. An `.env` made before database hardening needs the `POSTGRES_OWNER_*` and `POSTGRES_APP_*`
lines from `.env.example`. Each key is the output of `openssl rand -base64 32`. Account numbers stored with a lost or changed key
cannot be read. `.env` is not committed. Keep
`APP_ENV=development` for local use.

## Run with Docker

```bash
docker compose up -d --build --wait
```

- Application: http://localhost:5173
- API documentation: http://localhost:8000/api/docs
- PostgreSQL: `localhost:5433`

The `migrate` service creates the database accounts and applies migrations; the backend then adds the
demo logins. Source changes under `frontend/src` reload
automatically; for backend or dependency changes, run the command again.

```bash
docker compose logs -f backend
```

```bash
docker compose down
```

`docker compose down -v` also deletes the database.

## Run outside Docker

Start only the database:

```bash
docker compose up -d --wait db
```

Stop the Docker application first if it is running (`docker compose stop backend frontend`).

Backend, from `backend/`:

```bash
python3.13 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m app.db_setup
.venv/bin/python -m app.cli seed-demo
.venv/bin/uvicorn app.main:app --reload --port 8000
```

Frontend, from `frontend/`, in a second terminal:

```bash
npm ci
npm run dev
```

## Demo logins

Development only. These are the logins shown in the approved prototype.

| Username | Password | Role | Branch |
|---|---|---|---|
| `branch1` | `Branch@123` | Branch User | BR001 Main Branch |
| `branch2` | `Branch@123` | Branch User | BR002 Market Branch |
| `admin` | `Admin@123` | Head Office Admin | All |

## Managing users

There are no user screens. Run these from `backend/`, or put
`docker compose exec backend` in front of `python -m app.cli`.

```bash
.venv/bin/python -m app.cli set-status branch1 ACTIVE
```

```bash
.venv/bin/python -m app.cli create-user jdoe "J Doe" BRANCH --branch BR001
```

Statuses are `ACTIVE`, `INACTIVE` and `LOCKED`. Five wrong passwords lock an account. Sessions end
after 30 idle minutes or 8 hours.

## Tests

The database container must be running. Backend and end-to-end tests use the separate
`bank_cheque_test` database, which `pytest` empties on each run. Your development data is not touched.
End-to-end tests start their own servers on ports 8001 and 5174.

From `backend/`:

```bash
.venv/bin/python -m pytest
```

From `frontend/`:

```bash
npm run typecheck
npm test
npm run build
npx playwright install chromium
npm run e2e
```

## Configuration

| Variable | Meaning |
|---|---|
| `POSTGRES_USER`, `POSTGRES_PASSWORD` | Database administrator: account setup and backups only |
| `POSTGRES_OWNER_USER`, `POSTGRES_OWNER_PASSWORD` | Owns the tables; runs migrations |
| `POSTGRES_APP_USER`, `POSTGRES_APP_PASSWORD` | Restricted account the application uses |
| `POSTGRES_DB` | Database name |
| `POSTGRES_HOST`, `POSTGRES_PORT` | Used outside Docker (default `localhost:5433`) |
| `LOG_LEVEL` | Backend log level |
| `ACCOUNT_ENCRYPTION_KEY`, `ACCOUNT_HASH_KEY` | Encrypt account numbers and match duplicates |
| `APP_ENV` | `development` or `production` (the default: Secure cookies, no demo data) |
| `SESSION_IDLE_MINUTES`, `SESSION_MAX_HOURS`, `MAX_FAILED_LOGINS` | Default 30, 8 and 5; set for the backend process |
| `API_PROXY_TARGET` | Where the frontend server forwards `/api` (set by Compose) |

## Layout

```
backend/     FastAPI application (app/), Alembic migrations, tests
frontend/    React application (src/), Playwright tests (e2e/)
deployment/  Database initialisation scripts; production Compose, backup and restore
docs/        Specification, prototype, backlog, decisions, progress
```

## Notes

- This Compose setup is for development only. For production see `docs/DEPLOYMENT.md`.
- The browser calls `/api` on the frontend's own address, so no CORS setup is needed.
- API errors are returned as `{"error": {"code", "message", "request_id"}}`. The same request ID
  appears in the backend log and the `X-Request-ID` response header.
