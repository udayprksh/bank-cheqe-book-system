# Development Progress

**Current state:** Phase 6 is built and tested, and is waiting for the owner's verification and
approval. Phase 7 has not started. Results are in `TEST_RESULTS.md`.

Tasks and completion tests are in `BACKLOG.md`.

## Handover (2027-01-01)

**Start here:** `../CLAUDE.md` (rules), then this file, `DECISION_LOG.md` and `BACKLOG.md`.

- **Last approved phase:** 5.
- **Last completed phase:** 6, built and tested, **not yet verified or approved by the owner**.
  The checklist is below.
- **Next phase:** 7. Do not start it until the owner approves Phase 6 and asks for Phase 7.

### Features implemented

| Phase | Features |
|---|---|
| 1 | React, FastAPI, PostgreSQL, Alembic, Docker Compose, health checks, logging, standard errors |
| 2 | Login/logout, server-side sessions, lockout, `BRANCH`/`ADMIN` roles, branch scope, master data, demo seed, append-only audit |
| 3 | Branch dashboard, new request with CBS attestation, history, details and timeline, correct-and-resubmit, duplicate warning, account encryption, Help; dispatch and receipt screens are empty |
| 4 | Head Office dashboard, All Branch Requests with filters, Request Review, approve/return/reject with reasons, duplicate warning, version check against simultaneous decisions |
| 5 | Two global sequences, allocator service, per-book assignment ledger, Global Serial Control with pause/resume and Allocation History |
| 6 | Print Queue, Print Job Details, versioned template (uncalibrated), code configuration (empty), three-up overlay builder, sample preview; production output disabled |

Not built: Print Once, print jobs, verification, dispatch, receipt, Audit History screen.

### Database

PostgreSQL, Alembic head `0005`.

| Migration | Adds |
|---|---|
| `0001_baseline` | Empty baseline |
| `0002_identity_and_master_data` | `roles`, `branches`, `users`, `user_sessions`, `cheque_book_products`, `audit_events` (append-only); seeds roles and 16 products |
| `0003_cheque_book_requests` | `cheque_book_requests`, `request_history` (append-only), `request_no_seq` |
| `0004_serial_control` | `serial_sequence_controls` (forward-only), `serial_assignment_ledger` (only status may change, no overlaps), `assignment_no_seq`; seeds `SB` and `CA_FAMILY` |
| `0005_print_configuration` | `cheque_print_templates` (seeds uncalibrated `CHQ-3UP` v1), `cheque_print_code_mappings` (empty) |

### APIs (all under `/api/v1`)

| Area | Routes |
|---|---|
| Health | `GET /health`, `GET /health/db` |
| Auth | `POST /auth/login`, `GET /auth/me`, `POST /auth/logout` |
| Branch | `GET /branch/products`, `GET /branch/dashboard`, `GET,POST /branch/requests`, `GET /branch/requests/{id}`, `POST /branch/requests/{id}/resubmit` |
| Admin | `GET /admin/dashboard`, `GET /admin/branches`, `GET /admin/requests`, `GET /admin/requests/{id}`, `POST /admin/requests/{id}/start-review`, `.../approve`, `.../return`, `.../reject` |
| Serials (Admin) | `GET /admin/serial-sequences`, `GET /admin/serial-sequences/allocations`, `POST /admin/serial-sequences/{group}/pause`, `.../resume` |
| Print queue (Admin, read only) | `GET /admin/print-queue`, `GET /admin/print-queue/{id}`, `GET /admin/print-queue/{id}/preview?book=` |

### Files

Everything listed here was new with Phases 1–6.

| Where | Contents |
|---|---|
| Root | `CLAUDE.md`, `README.md`, `.gitignore`, `.env.example`, `docker-compose.yml`, `deployment/postgres-init/` |
| `docs/` | `BACKLOG.md`, `DECISION_LOG.md`, `DEVELOPMENT_PROGRESS.md`, `TEST_RESULTS.md` (the bank documents were not edited) |
| `backend/` | `app/{api,application,domain,infrastructure}`, `app/{config,main,seed,cli}.py`, `alembic/`, `tests/`, requirements, Dockerfile |
| `frontend/` | `src/{app,components,hooks,pages,services,test}`, `e2e/`, package and build config, Dockerfile |

Phase 4 specifically:
- **New:** `backend/app/api/{admin,schemas}.py`, `backend/app/application/review.py`,
  `backend/tests/{test_admin_review,test_review_concurrency}.py`,
  `frontend/src/components/{AdminRequestModal,Modal,RequestFacts}.tsx`,
  `frontend/src/services/adminApi.ts`, `frontend/src/pages/admin/`, `frontend/e2e/admin-review.spec.ts`
- **Changed:** `backend/app/{main.py,api/branch.py,application/requests.py,domain/requests.py}`,
  `frontend/src/app/{App.tsx,App.test.tsx,navigation.ts}`,
  `frontend/src/components/{RequestTable,RequestDetailModal}.tsx`, `README.md`, `CLAUDE.md`, `docs/`

Phase 5 specifically:
- **New:** `backend/alembic/versions/0004_serial_control.py`, `backend/app/{api,application,domain}/serials.py`,
  `backend/tests/{test_serials,test_serial_concurrency}.py`,
  `frontend/src/services/serialApi.ts`, `frontend/src/pages/admin/{SerialControlPage,serial.test}.tsx`,
  `frontend/e2e/serial-control.spec.ts`
- **Changed:** `backend/app/{main.py,infrastructure/models.py}`,
  `backend/tests/{test_admin_review,test_migrations}.py`, `frontend/src/app/{App.tsx,styles.css}`,
  `frontend/src/components/StatusBadge.tsx`, `CLAUDE.md`, `docs/`

Phase 6 specifically:
- **New:** `backend/alembic/versions/0005_print_configuration.py`,
  `backend/app/{api,application,domain}/printing.py`, `backend/tests/test_printing.py`,
  `frontend/src/services/printApi.ts`, `frontend/src/components/SheetPreview.tsx`,
  `frontend/src/pages/admin/{PrintQueuePage,PrintJobPage,print.test}.tsx`,
  `frontend/e2e/print-queue.spec.ts`
- **Changed:** `backend/app/{main.py,infrastructure/models.py}`, `backend/tests/test_migrations.py`,
  `frontend/src/app/{App.tsx,styles.css}`, `frontend/src/components/StatusBadge.tsx`, `CLAUDE.md`, `docs/`

### Outstanding bugs and unverified areas

No failing tests and no known functional bugs. Known issues are listed in `TEST_RESULTS.md`.

### Open decisions

- **Owner:** approve Phase 6 and its choices P23–P26. Supply a stationery reference in `docs/`.
- **Bank:** D2 (print failure) and B1–B6. All are in `DECISION_LOG.md`.

### Git status

Phases 1–6 are committed on branch `phases-1-4` and pushed to `origin`, **not merged into `main`**. The GitHub repository is public. Run `git log` and `git status` for the
current state.

### Environment

- Run: `docker compose up -d --build --wait`, then http://localhost:5173. Demo logins are in `../README.md`.
- `.env` is not in Git and holds the database password and account encryption keys. **Keep it:**
  without the keys, stored account numbers cannot be read. On a new machine, follow `../README.md`.
- The development database has made-up requests only and no serial allocations. `CBR-2027-000002`
  (CA, 2 × 25) was added and approved for the Phase 6 browser check.
- `../project-details/` must not be used.

### Phase 6 verification checklist (pending)

1. Run `docker compose up -d --build --wait`, open http://localhost:5173 and sign in as `admin`.
2. Open Print Queue: `CBR-2027-000002` is listed with `CA_FAMILY`, next serial 101, 2 × 25 and 18
   sheets.
3. Open View Details: production printing is disabled with its reasons, account and transaction codes
   show "Not configured", and the template is `UNCALIBRATED`.
4. In the preview, check the field positions against your stationery: address at the top, account
   number below it, customer name lower right, four values at the bottom.
5. Go to sheet 9: one leaf at the top, the other two blank. Switch to book 2.
6. Open the browser's print preview: the sample sheets do not appear.
7. Open Global Serial Control: both counters are still 101 and history is empty.

### Next: Phase 7 — Print outcome and physical verification

Tasks are in `BACKLOG.md`.

**Watch out for**
- Print Once calls `application.serials.allocate` inside one transaction with the ledger, print job and
  lock. `allocate` does not commit.
- Store a `domain.printing.PrintSnapshot` with the job, using the real serials. The account number is
  not in it; decrypt it only when building the restricted output, and audit that access.
- A template version used by a print job must become unchangeable (database trigger).
- Decide what Print Once does while `PRODUCTION_OUTPUT_ENABLED` is false or codes are unconfigured.
- The failure rule (D2) is still unconfirmed by the bank.

| # | Phase | Status | Started | Owner approved |
|---|---|---|---|---|
| 1 | Project setup and database foundation | Approved | 2027-01-01 | 2027-01-01 |
| 2 | Login, roles and master data | Approved | 2027-01-01 | 2027-01-01 |
| 3 | Branch User screens | Approved | 2027-01-01 | 2027-01-01 |
| 4 | Admin dashboard and request review | Approved | 2027-01-01 | 2027-01-01 |
| 5 | Global serial control and ledger | Approved | 2027-01-01 | 2027-01-01 |
| 6 | Print queue and cheque preview | Awaiting approval | 2027-01-01 | — |
| 7 | Print outcome and verification | Not started | — | — |
| 8 | Dispatch and branch receipt | Not started | — | — |
| 9 | Audit history and integration | Not started | — | — |
| 10 | UAT, fixes and deployment preparation | Not started | — | — |

## History

| Date | Entry |
|---|---|
| 2027-01-01 | Backlog, `CLAUDE.md` and decision log prepared; development sequence approved |
| 2027-01-01 | Phase 1 started and completed; awaiting approval |
| 2027-01-01 | Phase 1 approved. Phase 2 started and completed; awaiting approval |
| 2027-01-01 | Phase 2 approved. Phase 3 started and completed; awaiting approval |
| 2027-01-01 | Phase 3 approved. Phase 4 started and completed; awaiting approval |
| 2027-01-01 | Phase 4 approved. Phase 5 started and completed; awaiting approval |
| 2027-01-01 | Phase 5 approved. Phase 6 started and completed; awaiting approval |
