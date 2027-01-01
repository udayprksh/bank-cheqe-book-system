# Development Progress

**Current state:** Phase 4 is built and tested, and is waiting for the owner's verification and
approval. Phase 5 has not started. Results are in `TEST_RESULTS.md`.

Tasks and completion tests are in `BACKLOG.md`.

## Handover (2027-01-01)

**Start here:** `../CLAUDE.md` (rules), then this file, `DECISION_LOG.md` and `BACKLOG.md`.

- **Last approved phase:** 3.
- **Last completed phase:** 4, built and tested, **not yet verified or approved by the owner**.
  The checklist is below.
- **Next phase:** 5. Do not start it until the owner approves Phase 4 and asks for Phase 5.

### Features implemented

| Phase | Features |
|---|---|
| 1 | React, FastAPI, PostgreSQL, Alembic, Docker Compose, health checks, logging, standard errors |
| 2 | Login/logout, server-side sessions, lockout, `BRANCH`/`ADMIN` roles, branch scope, master data, demo seed, append-only audit |
| 3 | Branch dashboard, new request with CBS attestation, history, details and timeline, correct-and-resubmit, duplicate warning, account encryption, Help; dispatch and receipt screens are empty |
| 4 | Head Office dashboard, All Branch Requests with filters, Request Review, approve/return/reject with reasons, duplicate warning, version check against simultaneous decisions |

Not built: serials, ledger, printing, verification, dispatch, receipt, Audit History screen.

### Database

PostgreSQL, Alembic head `0003`. Phase 4 added no migration.

| Migration | Adds |
|---|---|
| `0001_baseline` | Empty baseline |
| `0002_identity_and_master_data` | `roles`, `branches`, `users`, `user_sessions`, `cheque_book_products`, `audit_events` (append-only); seeds roles and 16 products |
| `0003_cheque_book_requests` | `cheque_book_requests`, `request_history` (append-only), `request_no_seq` |

### APIs (all under `/api/v1`)

| Area | Routes |
|---|---|
| Health | `GET /health`, `GET /health/db` |
| Auth | `POST /auth/login`, `GET /auth/me`, `POST /auth/logout` |
| Branch | `GET /branch/products`, `GET /branch/dashboard`, `GET,POST /branch/requests`, `GET /branch/requests/{id}`, `POST /branch/requests/{id}/resubmit` |
| Admin | `GET /admin/dashboard`, `GET /admin/branches`, `GET /admin/requests`, `GET /admin/requests/{id}`, `POST /admin/requests/{id}/start-review`, `.../approve`, `.../return`, `.../reject` |

### Files

Everything listed here was new with Phases 1–4.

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

### Outstanding bugs and unverified areas

No failing tests and no known functional bugs. Known issues are listed in `TEST_RESULTS.md`.

### Open decisions

- **Owner:** approve Phase 4 and its choices P13–P19.
- **Bank:** D2 (print failure) and B1–B6. All are in `DECISION_LOG.md`.

### Git status

Phases 1–4 are committed on branch `phases-1-4`, created from `main` (`1ac1a6b`), and pushed to
`origin`. **Not merged into `main`.** The GitHub repository is public. `.DS_Store` changes were left out. Run `git log` and `git status` for the
current state.

### Environment

- Run: `docker compose up -d --build --wait`, then http://localhost:5173. Demo logins are in `../README.md`.
- `.env` is not in Git and holds the database password and account encryption keys. **Keep it:**
  without the keys, stored account numbers cannot be read. On a new machine, follow `../README.md`.
- The development database has one made-up request, `CBR-2027-000001`, in `UNDER_REVIEW`.
- `../project-details/` must not be used.

### Phase 4 verification checklist (pending)

1. As `admin`, review `CBR-2027-000001` from Request Review.
2. Return it without a reason (refused), then with one.
3. As `branch1`, read the reason, correct and resubmit.
4. As `admin`, approve it; it should show "Print Ready".
5. Submit the same account and product from `branch1` and `branch2`; review should warn and need a
   reason to approve.
6. Try the All Branch Requests filters and check the dashboard counts.

### Next: Phase 5 — Global serial control and assignment ledger

- [ ] `SB` and `CA_FAMILY` rows, next serial 101; map CA, CC and OD to `CA_FAMILY`
- [ ] Allocator service: one transaction, `SELECT ... FOR UPDATE`
- [ ] One ledger row per book; allocation columns immutable, only lifecycle status may change
- [ ] Database constraint against overlapping ranges
- [ ] Global Serial Control and Allocation History screens (sequence pause/resume only, D7)
- [ ] Concurrency tests on PostgreSQL
- [ ] API `/api/v1/admin/serial-sequences`; tables `serial_sequence_controls`, `serial_assignment_ledger`

**Done when:** concurrent tests show no duplicate or overlapping ranges, multiple books get separate
rows, and CA, CC and OD share one counter. Nothing in the app may trigger allocation before Print
Once (Phase 7), so Allocation History stays empty until then.

**Watch out for**
- Add migration `0004`, and update the expected head in `backend/tests/test_migrations.py`.
- `test_approve_makes_print_ready_without_serials` in `test_admin_review.py` asserts that no serial
  table exists. Change it to assert that approval leaves the ledger and counters untouched.
- Phase 6 will need a stationery reference in `docs/` (none yet).

| # | Phase | Status | Started | Owner approved |
|---|---|---|---|---|
| 1 | Project setup and database foundation | Approved | 2027-01-01 | 2027-01-01 |
| 2 | Login, roles and master data | Approved | 2027-01-01 | 2027-01-01 |
| 3 | Branch User screens | Approved | 2027-01-01 | 2027-01-01 |
| 4 | Admin dashboard and request review | Awaiting approval | 2027-01-01 | — |
| 5 | Global serial control and ledger | Not started | — | — |
| 6 | Print queue and cheque preview | Not started | — | — |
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
