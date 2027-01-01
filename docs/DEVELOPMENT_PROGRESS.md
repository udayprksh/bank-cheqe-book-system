# Development Progress

**Handover 2027-01-01.** Phase 10 is built, tested, committed and pushed, and **awaits the owner's
approval and UAT**. It is the last phase. The system is **not ready for production**
(`PRODUCTION_READINESS.md`).

**Database hardening** (approved corrections from `DATABASE_REVIEW.md`, not a new phase) is built and
tested, and **approved by the owner on 2027-01-01**; commit `2e727cc`. Migrations `0008`–`0014`.

**Reprint until Pass, with Cancel** (`PRINT_CHANGE_PROPOSAL.md`, decision D18, not a new phase) is
built and tested on 2027-01-01, **not yet committed**, and awaits the owner's manual check. Migration
`0015`.

**Start here:** `../CLAUDE.md` (rules), this file, `DECISION_LOG.md`, `TEST_RESULTS.md`, `BACKLOG.md`.

- **Last approved phase:** 9.
- **Last completed phase:** 10.
- **Next:** there is no Phase 11. Finish Phase 10: UAT, defect fixes, approval (see "Exact next phase and tasks").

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
| 9 | Audit history and integration | Approved | `a8ccee3` | 2027-01-01 |
| 10 | UAT, fixes and deployment preparation | **Awaiting approval and UAT** | `4a99d2b` | — |

## Features implemented

| Phase | Features |
|---|---|
| 1 | React, FastAPI, PostgreSQL, Alembic, Docker Compose, health checks, logging, standard errors |
| 2 | Login/logout, server-side sessions, lockout, `BRANCH`/`ADMIN` roles, branch scope, master data, demo seed, append-only audit |
| 3 | Branch dashboard, new request with CBS attestation, history and timeline, correct-and-resubmit, duplicate warning, account encryption, Help; dispatch and receipt screens connected in Phase 8 |
| 4 | Head Office dashboard, All Branch Requests with filters, review, approve/return/reject with reasons, version check |
| 5 | `SB` and `CA_FAMILY` sequences, allocator, per-book ledger, pause/resume, Allocation History |
| 6 | Print Queue, Print Job Details, uncalibrated template, empty code configuration, three-up overlay, sample preview |
| 7 | Print Once, permanent lock, single release of output, print outcome, physical verification, serial quarantine |
| 8 | Dispatch of verified books, ledger-based slip with logged copies, courier details, branch receipt and discrepancy report |
| 9 | Audit History with search, events for refused Print Once and print exceptions, last placeholder screen removed |
| 10 | Production Compose with HTTPS, CSV branch loading, backup and restore, deployment guide, readiness and UAT checklists |

Nothing has been deployed. Production printing is disabled.

## Database

PostgreSQL, Alembic head `0015`. The application connects as the restricted `cheque_runtime`; migrations
run as `cheque_owner` (`python -m app.db_setup`).

| Migration | Adds |
|---|---|
| `0001_baseline` | Empty baseline |
| `0002_identity_and_master_data` | `roles`, `branches`, `users`, `user_sessions`, `cheque_book_products`, `audit_events` (append-only); roles and 16 products |
| `0003_cheque_book_requests` | `cheque_book_requests`, `request_history` (append-only), `request_no_seq` |
| `0004_serial_control` | `serial_sequence_controls` (forward-only; `SB`, `CA_FAMILY`), `serial_assignment_ledger` (only status may change, no overlaps), `assignment_no_seq` |
| `0005_print_configuration` | `cheque_print_templates` (uncalibrated `CHQ-3UP` v1), `cheque_print_code_mappings` (empty) |
| `0006_print_jobs` | `print_jobs` (one per request, snapshot unchangeable), `cheque_books`, `print_verifications` (append-only), `print_job_no_seq`; `VOID` ranges stay void; used templates cannot change |
| `0007_dispatches` | `dispatches` (forward-only), `dispatch_items`, `dispatch_slips` (both append-only), `cheque_books.dispatch_id`, `dispatch_no_seq` |
| `0008`–`0014` | Protection triggers and lookup indexes (`DATABASE_REVIEW.md` section 9) |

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

Latest phase (10):
- **New:** `deployment/production/`, `frontend/{Dockerfile.prod,nginx.conf}`,
  `frontend/src/app/validationConfig.ts`, `backend/app/application/branches.py`,
  `backend/tests/test_deployment.py`, `docs/{DEPLOYMENT,PRODUCTION_READINESS,UAT_CHECKLIST}.md`
- **Changed:** `backend/app/{cli.py,main.py,application/audit_history.py}`, `frontend/src/main.tsx`,
  `README.md`, `CLAUDE.md`, `docs/`

## Outstanding bugs and open decisions

No failing tests and no known functional bugs. Known issues are in `PRODUCTION_READINESS.md`.

Open:
- **Owner:** approve Phase 10 and choices P42–P45; run UAT; supply a stationery reference; decide whether
  the public repository is acceptable (O1).
- **Bank:** D2 (print failure) and B1–B6.

## Git status

Branch `phases-1-4`, pushed to `origin`; last code commit `2e727cc`, followed only by documentation commits.
**Not merged into `main`**. `.DS_Store` is left out. Run `git status` for the current state.

## Environment

- Run: `docker compose up -d --build --wait`, then http://localhost:5173. Demo logins are in `../README.md`.
- `.env` is not in Git and holds the database password and account encryption keys. **Keep it:**
  without the keys, stored account numbers cannot be read.
- Development database (2027-01-01, at `0014`), made-up data only: `CBR-2027-000002` (CA, 2 × 25) is
  `PRINT_EXCEPTION` (`PJ-2027-000001`, recorded as failed, serials void);
  `-000001` `UNDER_REVIEW`, `-000003` `REJECTED`, `-000004` `PRINT_READY`.
- Backup from before hardening: `~/bank-cheque-backups/`.
- `../project-details/` must not be used.

## Exact next phase and tasks

The backlog ends at Phase 10. Start nothing new. What remains of it:

1. Owner runs `UAT_CHECKLIST.md` (29 cases plus extra checks) and records results and defects there.
   UAT-26 and UAT-27 are blocked (B2–B4). Decide UAT-23 (O4).
2. Fix only the reported defects; rerun all three test suites; update these documents.
3. Owner reads `DEPLOYMENT.md` (Restore especially) and `PRODUCTION_READINESS.md`, then approves Phase 10
   and P42–P45.

Afterwards, only with the owner's instruction: the gates in `PRODUCTION_READINESS.md`, and merging into
`main`. Never deploy without explicit authorization.

## Maintenance note

`application/print_jobs.record_outcome` sets job fields one at a time and reads `user.id` part way. With
an expired `user` object that read flushes a half-made outcome and the database refuses the second write.
Web requests are unaffected; a script or test calling the service must pass a freshly loaded user.

## History

| Date | Entry |
|---|---|
| 2027-01-01 | Backlog, `CLAUDE.md` and decision log prepared; sequence approved |
| 2027-01-01 | Phases 1–6 built and each approved in turn |
| 2027-01-01 | Phase 7 built, committed and pushed; awaiting approval |
| 2027-01-01 | Handover documentation updated |
| 2027-01-01 | Phase 7 approved; Phase 8 built, awaiting approval |
| 2027-01-01 | Phase 8 committed, pushed and approved; Phase 9 built, awaiting approval |
| 2027-01-01 | Phase 9 committed, pushed and approved; Phase 10 built, awaiting approval and UAT |
