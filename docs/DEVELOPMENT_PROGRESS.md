# Development Progress

**Handover 2027-01-01.** Phase 7 is built, tested, committed and pushed, and **awaits the owner's
verification and approval**. Phase 8 has not started.

**Start here:** `../CLAUDE.md` (rules), this file, `DECISION_LOG.md`, `TEST_RESULTS.md`, `BACKLOG.md`.

- **Last approved phase:** 6.
- **Last completed phase:** 7.
- **Next phase:** 8. Start only when the owner approves Phase 7 and asks for Phase 8.

## Phase status

| # | Phase | Status | Commit | Owner approved |
|---|---|---|---|---|
| 1 | Project setup and database foundation | Approved | `ab8cc2c` | 2027-01-01 |
| 2 | Login, roles and master data | Approved | `ab8cc2c` | 2027-01-01 |
| 3 | Branch User screens | Approved | `ab8cc2c` | 2027-01-01 |
| 4 | Admin dashboard and request review | Approved | `ab8cc2c` | 2027-01-01 |
| 5 | Global serial control and ledger | Approved | `464a57d` | 2027-01-01 |
| 6 | Print queue and cheque preview | Approved | `8007ce9` | 2027-01-01 |
| 7 | Print outcome and verification | **Awaiting approval** | `b6e2d9c` | — |
| 8 | Dispatch and branch receipt | Not started | — | — |
| 9 | Audit history and integration | Not started | — | — |
| 10 | UAT, fixes and deployment preparation | Not started | — | — |

## Features implemented

| Phase | Features |
|---|---|
| 1 | React, FastAPI, PostgreSQL, Alembic, Docker Compose, health checks, logging, standard errors |
| 2 | Login/logout, server-side sessions, lockout, `BRANCH`/`ADMIN` roles, branch scope, master data, demo seed, append-only audit |
| 3 | Branch dashboard, new request with CBS attestation, history and timeline, correct-and-resubmit, duplicate warning, account encryption, Help; dispatch and receipt screens are empty |
| 4 | Head Office dashboard, All Branch Requests with filters, review, approve/return/reject with reasons, version check |
| 5 | `SB` and `CA_FAMILY` sequences, allocator, per-book ledger, pause/resume, Allocation History |
| 6 | Print Queue, Print Job Details, uncalibrated template, empty code configuration, three-up overlay, sample preview |
| 7 | Print Once, permanent lock, single release of output, print outcome, physical verification, serial quarantine |

Not built: dispatch, branch receipt, Audit History screen, production deployment. Production printing
is disabled.

## Database

PostgreSQL, Alembic head `0006`.

| Migration | Adds |
|---|---|
| `0001_baseline` | Empty baseline |
| `0002_identity_and_master_data` | `roles`, `branches`, `users`, `user_sessions`, `cheque_book_products`, `audit_events` (append-only); roles and 16 products |
| `0003_cheque_book_requests` | `cheque_book_requests`, `request_history` (append-only), `request_no_seq` |
| `0004_serial_control` | `serial_sequence_controls` (forward-only; `SB`, `CA_FAMILY`), `serial_assignment_ledger` (only status may change, no overlaps), `assignment_no_seq` |
| `0005_print_configuration` | `cheque_print_templates` (uncalibrated `CHQ-3UP` v1), `cheque_print_code_mappings` (empty) |
| `0006_print_jobs` | `print_jobs` (one per request, snapshot unchangeable), `cheque_books`, `print_verifications` (append-only), `print_job_no_seq`; `VOID` ranges stay void; used templates cannot change |

## APIs (all under `/api/v1`)

| Area | Routes |
|---|---|
| Health | `GET /health`, `GET /health/db` |
| Auth | `POST /auth/login`, `GET /auth/me`, `POST /auth/logout` |
| Branch | `GET /branch/products`, `GET /branch/dashboard`, `GET,POST /branch/requests`, `GET /branch/requests/{id}`, `POST /branch/requests/{id}/resubmit` |
| Admin requests | `GET /admin/dashboard`, `GET /admin/branches`, `GET /admin/requests`, `GET /admin/requests/{id}`, `POST /admin/requests/{id}/start-review`, `.../approve`, `.../return`, `.../reject` |
| Serials | `GET /admin/serial-sequences`, `GET .../allocations`, `POST .../{group}/pause`, `.../{group}/resume` |
| Print queue | `GET /admin/print-queue`, `.../{id}`, `.../{id}/preview?book=` |
| Print jobs | `GET /admin/print-jobs`, `.../{request_id}`, `.../checklist`; `POST /admin/requests/{id}/consume-print-authorization`, `.../print-output`, `.../record-print-result`, `.../verify-print` |

## Files

Layout: `backend/` (`app/{api,application,domain,infrastructure}`, `alembic/`, `tests/`), `frontend/`
(`src/{app,components,hooks,pages,services,test}`, `e2e/`), `deployment/`, `docs/`. The bank documents
in `docs/` were not edited. Per-phase file lists: `git show --stat <commit>` (commits above).

Latest phase (7):
- **New:** `backend/alembic/versions/0006_print_jobs.py`, `backend/app/{api,application}/print_jobs.py`,
  `backend/tests/{test_print_jobs,test_print_concurrency}.py`,
  `frontend/src/components/{PrintOnceButton,PrintOutputPanel}.tsx`,
  `frontend/src/pages/admin/{VerificationPage,VerifyJobPage,verify.test}.tsx`,
  `frontend/e2e/print-once.spec.ts`
- **Changed:** `backend/app/{main.py,infrastructure/models.py,api/printing.py,application/serials.py}`,
  `backend/app/domain/{printing,requests}.py`, `backend/tests/{test_migrations,test_printing}.py`,
  `frontend/src/app/{App.tsx,styles.css}`, `frontend/src/components/{SheetPreview,StatusBadge}.tsx`,
  `frontend/src/services/printApi.ts`, `frontend/src/pages/admin/{PrintJobPage,PrintQueuePage,print.test}.tsx`,
  `frontend/e2e/serial-control.spec.ts`, `CLAUDE.md`, `docs/`

## Outstanding bugs and open decisions

No failing tests and no known functional bugs. Known gaps are in `TEST_RESULTS.md`.

Open, all recorded in `DECISION_LOG.md`:
- **Owner:** approve Phase 7 and choices P27–P31; supply a stationery reference in `docs/`; decide
  whether the public repository is acceptable (O1).
- **Bank:** D2 (print failure) and B1–B6.

## Git status

Branch `phases-1-4` (the name is historical; it holds Phases 1–7), last code commit `b6e2d9c`, pushed to
`origin`, **not merged into `main`** (`1ac1a6b`). This handover update is committed and pushed after it.
The tracked macOS file `.DS_Store` shows as modified and is deliberately left out of commits. Run
`git status` for the current state.

## Environment

- Run: `docker compose up -d --build --wait`, then http://localhost:5173. Demo logins are in `../README.md`.
- `.env` is not in Git and holds the database password and account encryption keys. **Keep it:**
  without the keys, stored account numbers cannot be read.
- Development database (checked at handover), made-up data only: `CBR-2027-000001` `UNDER_REVIEW`,
  `CBR-2027-000002` (CA, 2 × 25) `PRINT_READY`; both sequences at 101 and active; no print jobs.
- `../project-details/` must not be used.

## Phase 7 verification checklist (pending)

Print Once cannot be undone. Use made-up requests.

1. Sign in as `admin`. Print Queue → `CBR-2027-000002` → View Details → Print Once. Cancel once, then
   confirm: `PRINT LOCKED`, ranges 101–125 and 126–150.
2. Global Serial Control: next `CA_FAMILY` serial is 151; history has two rows.
3. Print Verification → Open Job → Show Print Output → Print Now: the print preview has 18 pages marked
   `TEST ONLY`.
4. Reload: the output cannot be shown again.
5. Record as printed with 18 sheets, tick every item, PASS.
6. Approve a second request, Print Once, record as failed: `PRINT EXCEPTION`, ranges quarantined, no way
   to print again.

## Next: Phase 8 — Dispatch and branch receipt

- [ ] Select verified books for one destination branch; create the dispatch and its number
- [ ] Slip generated from the ledger; copies marked and logged
- [ ] Courier and tracking; mark dispatched
- [ ] Branch: My Dispatches, Confirm Receipt, remarks, discrepancy
- [ ] Tables `dispatches`, `dispatch_items`, `dispatch_slips`; APIs `/api/v1/admin/dispatches/*`,
      `/api/v1/branch/dispatches/*`

**Done when:** unverified or already dispatched books are refused, slip serials match the ledger, and
only the destination branch can confirm.

**Watch out for**
- Select only `cheque_books` with status `VERIFIED`. The table has no dispatch column yet.
- Slip serials come from `serial_assignment_ledger`; its status moves to `DISPATCHED`, then `RECEIVED`.
- Extend `TRANSITIONS`: `PRINT_VERIFIED_APPROVED` → `DISPATCHED` → `RECEIVED`.
- Next migration is `0007`; update the expected head in `backend/tests/test_migrations.py`.
- Branch routes take the branch from the signed-in user, never from the client.
- PostgreSQL names are limited to 63 characters.
- End-to-end specs run in parallel on a database that keeps its rows: use a distinct account-number
  prefix per spec and do not assume counters are at 101.

## History

| Date | Entry |
|---|---|
| 2027-01-01 | Backlog, `CLAUDE.md` and decision log prepared; sequence approved |
| 2027-01-01 | Phases 1–6 built and each approved in turn |
| 2027-01-01 | Phase 7 built, committed and pushed; awaiting approval |
| 2027-01-01 | Handover documentation updated |
