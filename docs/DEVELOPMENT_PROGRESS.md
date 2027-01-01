# Development Progress

**Handover 2027-01-01.** Phase 9 is built, tested, committed and pushed, and **awaits the owner's
verification and approval**. Phase 10 has not started.

**Start here:** `../CLAUDE.md` (rules), this file, `DECISION_LOG.md`, `TEST_RESULTS.md`, `BACKLOG.md`.

- **Last approved phase:** 8.
- **Last completed phase:** 9.
- **Next phase:** 10. Start only when the owner approves Phase 9 and asks for Phase 10.

## Phase status

| # | Phase | Status | Commit | Owner approved |
|---|---|---|---|---|
| 1 | Project setup and database foundation | Approved | `ab8cc2c` | 2027-01-01 |
| 2 | Login, roles and master data | Approved | `ab8cc2c` | 2027-01-01 |
| 3 | Branch User screens | Approved | `ab8cc2c` | 2027-01-01 |
| 4 | Admin dashboard and request review | Approved | `ab8cc2c` | 2027-01-01 |
| 5 | Global serial control and ledger | Approved | `464a57d` | 2027-01-01 |
| 6 | Print queue and cheque preview | Approved | `8007ce9` | 2027-01-01 |
| 7 | Print outcome and verification | Approved | `b6e2d9c` | 2027-01-01 |
| 8 | Dispatch and branch receipt | Approved | `9074337` | 2027-01-01 |
| 9 | Audit history and integration | **Awaiting approval** | `a8ccee3` | — |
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
| 8 | Dispatch of verified books, ledger-based slip with logged copies, courier details, branch receipt and discrepancy report |
| 9 | Audit History with search, events for refused Print Once and print exceptions, last placeholder screen removed |

Not built: production deployment. Production printing
is disabled.

## Database

PostgreSQL, Alembic head `0007`.

| Migration | Adds |
|---|---|
| `0001_baseline` | Empty baseline |
| `0002_identity_and_master_data` | `roles`, `branches`, `users`, `user_sessions`, `cheque_book_products`, `audit_events` (append-only); roles and 16 products |
| `0003_cheque_book_requests` | `cheque_book_requests`, `request_history` (append-only), `request_no_seq` |
| `0004_serial_control` | `serial_sequence_controls` (forward-only; `SB`, `CA_FAMILY`), `serial_assignment_ledger` (only status may change, no overlaps), `assignment_no_seq` |
| `0005_print_configuration` | `cheque_print_templates` (uncalibrated `CHQ-3UP` v1), `cheque_print_code_mappings` (empty) |
| `0006_print_jobs` | `print_jobs` (one per request, snapshot unchangeable), `cheque_books`, `print_verifications` (append-only), `print_job_no_seq`; `VOID` ranges stay void; used templates cannot change |
| `0007_dispatches` | `dispatches` (forward-only), `dispatch_items`, `dispatch_slips` (both append-only), `cheque_books.dispatch_id`, `dispatch_no_seq` |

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
| Dispatch | `GET,POST /admin/dispatches`, `GET .../available`, `PUT .../{id}`, `POST .../{id}/mark-dispatched`, `GET .../{id}/dispatch-slip`, `POST .../{id}/dispatch-slip/print-record` |
| Receipt | `GET /branch/dispatches`, `POST .../{id}/confirm-receipt`, `.../{id}/report-discrepancy` |
| Audit | `GET /admin/audit?search=&before_id=` |

## Files

Layout: `backend/` (`app/{api,application,domain,infrastructure}`, `alembic/`, `tests/`), `frontend/`
(`src/{app,components,hooks,pages,services,test}`, `e2e/`), `deployment/`, `docs/`. The bank documents
in `docs/` were not edited. Per-phase file lists: `git show --stat <commit>` (commits above).

Latest phase (9):
- **New:** `backend/app/{api/audit.py,application/audit_history.py}`, `backend/tests/test_audit.py`,
  `frontend/src/pages/admin/{AuditPage,audit.test}.tsx`, `frontend/src/services/auditApi.ts`
- **Changed:** `backend/app/{main.py,application/print_jobs.py,application/dispatches.py}`,
  `frontend/src/app/{App.tsx,navigation.ts}`, `frontend/e2e/dispatch.spec.ts`, `CLAUDE.md`, `docs/`
- **Removed:** `frontend/src/pages/PlaceholderPage.tsx`

## Outstanding bugs and open decisions

No failing tests and no known functional bugs. Known gaps are in `TEST_RESULTS.md`.

Open, all recorded in `DECISION_LOG.md`:
- **Owner:** approve Phase 9 and choices P38–P41; supply a stationery reference in `docs/`; decide
  whether the public repository is acceptable (O1).
- **Bank:** D2 (print failure) and B1–B6.

## Git status

Branch `phases-1-4` (the name is historical; it holds Phases 1–9), last code commit `a8ccee3`, pushed to
`origin`, **not merged into `main`**. This handover update is committed and pushed after it.
The tracked macOS file `.DS_Store` shows
as modified and is deliberately left out of commits. Run `git status` for the current state.

## Environment

- Run: `docker compose up -d --build --wait`, then http://localhost:5173. Demo logins are in `../README.md`.
- `.env` is not in Git and holds the database password and account encryption keys. **Keep it:**
  without the keys, stored account numbers cannot be read.
- Development database (checked at handover), made-up data only: `CBR-2027-000001` `UNDER_REVIEW`,
  `-000002` (CA, 2 × 25) and `-000004` (SB, 1 × 20) `PRINT_READY`, `-000003` `REJECTED`; both sequences
  at 101; no print jobs, so nothing to dispatch yet.
- `../project-details/` must not be used.

## Phase 9 verification checklist (pending)

Print Once and dispatch cannot be undone. Use made-up requests. Demo logins are in `../README.md`.

1. As `admin`, Audit History lists earlier logins and requests, newest first. Search `login`, then
   `CBR-2027-000002`.
2. Take `CBR-2027-000002` through Print Once, printed (18 sheets), PASS, dispatch and receipt by
   `branch1`. Search its number: each step is listed with its user.
3. Take `CBR-2027-000004` through Print Once and record it as failed: `PRINT EXCEPTION` is listed with
   your reason and the quarantined serials.
4. No full account number appears anywhere in Audit History.
5. As `branch1`, there is no Audit History menu item, and `/admin/audit` is not accessible.

## Next: Phase 10 — UAT, fixes and deployment preparation

- [ ] Backend, frontend, API integration and Playwright runs; regression
- [ ] Manual UAT checklist; fix reported defects
- [ ] Production Docker configuration, backup/restore, deployment guide, readiness checklist

**Watch out for**
- Production printing stays disabled until stationery, coordinates, MICR and printer are validated and
  Bank Operations approves. Never deploy without explicit authorization.

## History

| Date | Entry |
|---|---|
| 2027-01-01 | Backlog, `CLAUDE.md` and decision log prepared; sequence approved |
| 2027-01-01 | Phases 1–6 built and each approved in turn |
| 2027-01-01 | Phase 7 built, committed and pushed; awaiting approval |
| 2027-01-01 | Handover documentation updated |
| 2027-01-01 | Phase 7 approved; Phase 8 built, awaiting approval |
| 2027-01-01 | Phase 8 committed, pushed and approved; Phase 9 built, awaiting approval |
