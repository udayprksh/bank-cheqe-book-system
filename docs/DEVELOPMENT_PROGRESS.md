# Development Progress

**Current state:** Phase 7 is built and tested, and is waiting for the owner's verification and
approval. Phase 8 has not started. Results are in `TEST_RESULTS.md`.

Tasks and completion tests are in `BACKLOG.md`.

## Handover (2027-01-01)

**Start here:** `../CLAUDE.md` (rules), then this file, `DECISION_LOG.md` and `BACKLOG.md`.

- **Last approved phase:** 6.
- **Last completed phase:** 7, built and tested, **not yet verified or approved by the owner**.
  The checklist is below.
- **Next phase:** 8. Do not start it until the owner approves Phase 7 and asks for Phase 8.

### Features implemented

| Phase | Features |
|---|---|
| 1 | React, FastAPI, PostgreSQL, Alembic, Docker Compose, health checks, logging, standard errors |
| 2 | Login/logout, server-side sessions, lockout, `BRANCH`/`ADMIN` roles, branch scope, master data, demo seed, append-only audit |
| 3 | Branch dashboard, new request with CBS attestation, history, details and timeline, correct-and-resubmit, duplicate warning, account encryption, Help; dispatch and receipt screens are empty |
| 4 | Head Office dashboard, All Branch Requests with filters, Request Review, approve/return/reject with reasons, duplicate warning, version check against simultaneous decisions |
| 5 | Two global sequences, allocator service, per-book assignment ledger, Global Serial Control with pause/resume and Allocation History |
| 6 | Print Queue, Print Job Details, versioned template (uncalibrated), code configuration (empty), three-up overlay builder, sample preview; production output disabled |
| 7 | Print Once, permanent lock, single release of restricted output, print outcome, physical verification, serial quarantine |

Not built: dispatch, receipt, Audit History screen.

### Database

PostgreSQL, Alembic head `0006`.

| Migration | Adds |
|---|---|
| `0001_baseline` | Empty baseline |
| `0002_identity_and_master_data` | `roles`, `branches`, `users`, `user_sessions`, `cheque_book_products`, `audit_events` (append-only); seeds roles and 16 products |
| `0003_cheque_book_requests` | `cheque_book_requests`, `request_history` (append-only), `request_no_seq` |
| `0004_serial_control` | `serial_sequence_controls` (forward-only), `serial_assignment_ledger` (only status may change, no overlaps), `assignment_no_seq`; seeds `SB` and `CA_FAMILY` |
| `0005_print_configuration` | `cheque_print_templates` (seeds uncalibrated `CHQ-3UP` v1), `cheque_print_code_mappings` (empty) |
| `0006_print_jobs` | `print_jobs` (one per request, snapshot unchangeable), `cheque_books`, `print_verifications` (append-only), `print_job_no_seq`; quarantined ranges stay `VOID`; used templates cannot change |

### APIs (all under `/api/v1`)

| Area | Routes |
|---|---|
| Health | `GET /health`, `GET /health/db` |
| Auth | `POST /auth/login`, `GET /auth/me`, `POST /auth/logout` |
| Branch | `GET /branch/products`, `GET /branch/dashboard`, `GET,POST /branch/requests`, `GET /branch/requests/{id}`, `POST /branch/requests/{id}/resubmit` |
| Admin | `GET /admin/dashboard`, `GET /admin/branches`, `GET /admin/requests`, `GET /admin/requests/{id}`, `POST /admin/requests/{id}/start-review`, `.../approve`, `.../return`, `.../reject` |
| Serials (Admin) | `GET /admin/serial-sequences`, `GET /admin/serial-sequences/allocations`, `POST /admin/serial-sequences/{group}/pause`, `.../resume` |
| Print queue (Admin, read only) | `GET /admin/print-queue`, `GET /admin/print-queue/{id}`, `GET /admin/print-queue/{id}/preview?book=` |
| Print jobs (Admin) | `GET /admin/print-jobs`, `.../{request_id}`, `.../checklist`; `POST /admin/requests/{id}/consume-print-authorization`, `.../print-output`, `.../record-print-result`, `.../verify-print` |

### Files

Everything listed here was new with Phases 1–7.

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

Phase 7 specifically:
- **New:** `backend/alembic/versions/0006_print_jobs.py`, `backend/app/{api,application}/print_jobs.py`,
  `backend/tests/{test_print_jobs,test_print_concurrency}.py`,
  `frontend/src/components/{PrintOnceButton,PrintOutputPanel}.tsx`,
  `frontend/src/pages/admin/{VerificationPage,VerifyJobPage,verify.test}.tsx`,
  `frontend/e2e/print-once.spec.ts`
- **Changed:** `backend/app/{main.py,infrastructure/models.py,api/printing.py}`,
  `backend/app/domain/{printing,requests}.py`, `backend/app/application/serials.py` (comment),
  `backend/tests/{test_migrations,test_printing}.py`, `frontend/src/{app,components,services}`,
  `frontend/src/pages/admin/{PrintJobPage,PrintQueuePage,print.test}.tsx`,
  `frontend/e2e/serial-control.spec.ts`, `CLAUDE.md`, `docs/`

### Outstanding bugs and unverified areas

No failing tests and no known functional bugs. Known issues are listed in `TEST_RESULTS.md`.

### Open decisions

- **Owner:** approve Phase 7 and its choices P27–P31. Supply a stationery reference in `docs/`.
- **Bank:** D2 (print failure) and B1–B6. All are in `DECISION_LOG.md`.

### Git status

Phases 1–7 are committed on branch `phases-1-4` and pushed to `origin`, **not merged into `main`**. The GitHub repository is public. Run `git log` and `git status` for the
current state.

### Environment

- Run: `docker compose up -d --build --wait`, then http://localhost:5173. Demo logins are in `../README.md`.
- `.env` is not in Git and holds the database password and account encryption keys. **Keep it:**
  without the keys, stored account numbers cannot be read. On a new machine, follow `../README.md`.
- The development database has made-up requests only and no serial allocations. `CBR-2027-000002`
  (CA, 2 × 25) was added and approved for the Phase 6 browser check.
- `../project-details/` must not be used.

### Phase 7 verification checklist (pending)

Print Once cannot be undone. Use made-up requests; `CBR-2027-000002` is waiting in the queue.

1. Run `docker compose up -d --build --wait`, open http://localhost:5173 and sign in as `admin`.
2. Print Queue → View Details → Print Once. Cancel once, then confirm. The job shows `PRINT LOCKED` and
   ranges 101–125 and 126–150 from `CA_FAMILY`.
3. Global Serial Control: next `CA_FAMILY` serial is 151 and the history has two rows.
4. Open the job from Print Verification, choose Show Print Output, then Print Now and check the print
   preview: 18 pages marked `TEST ONLY`.
5. Reload the page: the output cannot be shown again.
6. Record the outcome as printed with 18 sheets, then tick every item and PASS.
7. Approve a second request, use Print Once and record it as failed: status `PRINT EXCEPTION`, ranges
   quarantined, no way to print again.

### Next: Phase 8 — Dispatch and branch receipt

Tasks are in `BACKLOG.md`.

**Watch out for**
- Only `cheque_books` with status `VERIFIED` and not already dispatched may be selected.
- `cheque_books` has no dispatch column yet; add it with the dispatch tables.
- Slip serials come from `serial_assignment_ledger`. Ledger status moves to `DISPATCHED`, then
  `RECEIVED`.
- Extend `TRANSITIONS`: `PRINT_VERIFIED_APPROVED` → `DISPATCHED` → `RECEIVED`.

| # | Phase | Status | Started | Owner approved |
|---|---|---|---|---|
| 1 | Project setup and database foundation | Approved | 2027-01-01 | 2027-01-01 |
| 2 | Login, roles and master data | Approved | 2027-01-01 | 2027-01-01 |
| 3 | Branch User screens | Approved | 2027-01-01 | 2027-01-01 |
| 4 | Admin dashboard and request review | Approved | 2027-01-01 | 2027-01-01 |
| 5 | Global serial control and ledger | Approved | 2027-01-01 | 2027-01-01 |
| 6 | Print queue and cheque preview | Approved | 2027-01-01 | 2027-01-01 |
| 7 | Print outcome and verification | Awaiting approval | 2027-01-01 | — |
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
| 2027-01-01 | Phase 6 approved. Phase 7 started and completed; awaiting approval |
