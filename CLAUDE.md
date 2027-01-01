# Bank Cheque Book Request & Central Printing System

Branches submit cheque book requests. Head Office reviews, allocates serials, prints, verifies and
dispatches. The branch confirms receipt.

**Status:** 10-phase sequence approved (2027-01-01). Phase 10 built, awaiting owner approval and UAT. Current state: `docs/DEVELOPMENT_PROGRESS.md`.

## Sources

Read from `docs/` only. **Do not use `project-details/`.**

| File in `docs/` | Governs |
|---|---|
| `..._CONSOLIDATED_MASTER_v1_5.docx` | Business rules, data, states, controls |
| `cheque_book_management_prototype.html` | Screen layout, labels, navigation |
| `..._Statement_of_Work_v1_0.docx` | Scope and acceptance |
| `..._Development_and_Testing_Plan_v1_1.docx` | Process and test guidance (its 0–11 phases are replaced) |
| `BACKLOG.md` | The 10 phases, their tasks and completion tests |
| `DECISION_LOG.md` | Approved decisions and open bank inputs |
| `DEVELOPMENT_PROGRESS.md` | Phase status |

Precedence: owner's instructions and decisions in `DECISION_LOG.md`, then Master v1.5 (behaviour)
or the prototype (layout), then the SOW, then the Plan. The prototype is a simulation: its retry flow,
sequence timing and in-browser logic are **not** authoritative. If sources conflict and no decision is
recorded, stop and ask.

## Working rules

- One phase at a time. Never start the next phase without the owner's explicit approval.
- Each phase: read the requirements; list affected screens, APIs and tables; implement only that phase;
  run tests; fix what the phase broke; update `docs/DEVELOPMENT_PROGRESS.md` and `docs/TEST_RESULTS.md`; give
  startup steps, demo credentials and a manual verification checklist; then stop.
- Never report a test as passed unless it ran.
- No features beyond the approved prototype and Master v1.5. No extra reports, dashboards, notifications,
  printer-management modules or customer portals.
- No unnecessary frameworks, dependencies or refactoring.
- Never deploy to production without explicit authorization.
- Synthetic data only. Never commit secrets or real customer data.

## Stack

- Frontend: React, TypeScript, Vite, React Router, TanStack Query, React Hook Form, Zod
- Backend: Python, FastAPI, Pydantic v2, SQLAlchemy 2.x, Alembic
- Database: PostgreSQL
- Tests: Pytest, HTTPX, Vitest, React Testing Library, Playwright
- Deployment: Docker, Docker Compose

Layout: `frontend/`, `backend/` (`api`, `domain`, `application`, `infrastructure`, `tests`),
`deployment/`, `docs/`. ## Commands

Setup and full instructions are in `README.md`; production in `docs/DEPLOYMENT.md`.

| Task | Command (folder) |
|---|---|
| Run everything | `docker compose up -d --build --wait` (root) |
| Database only | `docker compose up -d --wait db` (root) |
| Set up accounts and migrate | `.venv/bin/python -m app.db_setup` (`backend/`) |
| New migration | `.venv/bin/alembic revision --autogenerate -m "..."` (`backend/`) |
| Backend tests | `.venv/bin/python -m pytest` (`backend/`) |
| Frontend checks | `npm run typecheck && npm test && npm run build` (`frontend/`) |
| End to end | `npm run e2e` (`frontend/`) |

## Business invariants

**Access**
- Two roles: `BRANCH` and `ADMIN`.
- Branch scope comes from the authenticated user. Never trust a client-supplied `branch_id`.
- The backend decides authorization, state transitions, serials and print locking. React does not.

**Serials**
- Exactly two global sequences: `SB` (SB) and `CA_FAMILY` (CA, CC, OD). Initial next serial 101,
  subject to bank approval. No branch-specific sequence.
- No allocation at submission or approval. Allocation happens only at the first print, once per request.
- Lock the sequence row with `SELECT ... FOR UPDATE`. One ledger row per book. No overlap, reuse,
  reset or backward movement.
- Dispatch slip serials come only from the ledger.

**Printing**
- The first print allocates serials, writes the ledger and creates the one print job in one
  transaction. Output is exposed only after commit.
- The same job may be printed again, with the same serials, until Pass or Cancel (decision D18).
  Each release is counted and audited. Pass and Cancel close the job for good.
- No route allocates a second time, gives serials back or reopens a closed job.
- Cancel makes the request `PRINT_EXCEPTION` and quarantines the range. The bank has not yet
  confirmed this policy. Do not change it or invent another.
- Variable data only. Never draw bank artwork or security features.
  The screen preview sits on a scan of the stationery (decision D19); it is never printed.
- Three leaves per sheet (top, middle, bottom); sheets per book = `ceil(leaves / 3)`; unused positions
  stay blank. Leaf counts: 20, 25, 50, 100.
- Positions: branch address below the pre-printed bank name; account number in the A/C box; customer
  name above "Please sign above"; cheque number, MICR code, account code, transaction code at bottom
  centre.
- Sources: address and MICR code from Branch Master; name and account number from the request; cheque
  number from the ledger; account and transaction codes from bank-approved configuration.
- Snapshot template version, address, MICR code, codes, sheet count and serials at authorization.
- Do not invent coordinates, MICR formats or codes. Coordinates are in millimetres. Production output
  stays disabled until stationery, MICR and printer are validated and Bank Operations approves.

**Data and audit**
- Encrypt account numbers at rest; mask them in normal UI, slips and logs.
- Audit events are append-only and written in the same transaction as the action.

## Conventions

- The app connects as a restricted database account; migrations run as the owner. A new table needs
  an entry in `infrastructure/db_permissions.py`.
- Protect routes with `require_admin`, `require_branch_user` or `branch_scope` (`app/api/deps.py`).
- Non-GET requests need the `X-Requested-With: cheque-app` header; the frontend client adds it.
- The session cookie is scoped to `/api`.
- Never put account numbers in URLs, logs or audit data. Use `infrastructure/account_crypto.py`.
- Assign serials only with `application.serials.allocate`, called by the first print
  (`application.print_jobs`). Full account numbers leave the server only in the print output release.
- Change a request's status only with `application.requests.transition`; allowed moves are in
  `domain/requests.py`. It writes `request_history` in the same transaction.
