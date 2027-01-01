# Project Backlog — 10 Phases

**Approval:** sequence approved on 2027-01-01. Each phase still needs the owner's go-ahead to start.

Replaces the 0–11 phase roadmap in the Development and Testing Plan v1.1.

## Summary

| # | Phase | Screens | Status |
|---|---|---|---|
| 1 | Project setup and database foundation | Health check only | Approved |
| 2 | Login, roles and master data | Login, header, sidebar, footer | Approved |
| 3 | Branch User screens | Dashboard, New Request, History, Details, Dispatch & Receipt (empty) | Approved |
| 4 | Admin dashboard and request review | Admin Dashboard, All Requests, Review, Details | Approved |
| 5 | Global serial control and ledger | Global Serial Control, Allocation History | Approved |
| 6 | Print queue and cheque preview | Print Queue, Print Job Details, Preview | Approved |
| 7 | Print outcome and verification | Print Verification | Approved |
| 8 | Dispatch and branch receipt | Dispatch Management, Dispatch Slip, My Dispatches, Confirm Receipt | Approved |
| 9 | Audit history and integration | Audit History | Approved |
| 10 | UAT, fixes and deployment preparation | All | Awaiting approval |

Every phase ends with: tests run, `DEVELOPMENT_PROGRESS.md` and `TEST_RESULTS.md` updated, startup
steps, demo credentials where applicable, a manual verification checklist, and a stop for approval.

---

## Phase 1 — Project setup and database foundation

**Tasks**
- [x] React + TypeScript + Vite app with React Router and TanStack Query
- [x] FastAPI app with environment-based configuration
- [x] PostgreSQL, SQLAlchemy session, Alembic, initial migration
- [x] Docker Compose; `.env.example`
- [x] Frontend-to-backend connection
- [x] Logging, request ID, standard error response
- [x] Pytest + HTTPX, Vitest + React Testing Library, Playwright scaffolding
- [x] README, CLAUDE.md commands, `docs/DEVELOPMENT_PROGRESS.md`, `docs/TEST_RESULTS.md`

**API:** health and database health. **Tables:** none beyond the migration baseline.

**Done when:** frontend and backend start, the database connects, the migration runs, and the frontend
calls FastAPI. No business screens.

## Phase 2 — Login, roles and master data

**Tasks**
- [x] Login, logout, current user; password hashing; session expiry
- [x] User status: active, inactive, locked after repeated failures
- [x] `BRANCH` / `ADMIN` enforcement and branch-scope dependency
- [x] Master data: Role, Branch (address, MICR code), User, Cheque Book Product (SB, CA, CC, OD;
      20, 25, 50, 100 leaves)
- [x] Synthetic seed: two branches, two Branch Users, one Admin
- [x] Audit table and writer, used for login and logout from this phase on
- [x] Login screen, header, sidebar, footer, role-based redirect

**API:** `/api/v1/auth/*`. **Tables:** `roles`, `branches`, `users`, `cheque_book_products`,
`audit_events`, `user_sessions`. Users and master data are loaded by script; there are no maintenance screens.

**Done when:** each role reaches its own dashboard, inactive and locked users are blocked, and
cross-branch access is denied by the API.

## Phase 3 — Branch User screens

**Tasks**
- [x] Dashboard: Total, Submitted, Printed, Dispatched, Received, Recent Requests
- [x] New Request: customer name, account number, product, books, leaves, remarks, CBS
      manual-verification attestation
- [x] Request number generation; backend validation; account encryption; duplicate warning
- [x] Request History (masked account) and Request Details with status timeline
- [x] Correct and resubmit a returned request
- [x] Dispatch & Receipt screens with empty states (connected in Phase 8)
- [x] Help & Guidelines, with wording that matches the no-retry policy (see D8)

**API:** `/api/v1/branch/dashboard`, `/api/v1/branch/requests/*`.
**Tables:** `cheque_book_requests`, `request_history`.

**Done when:** requests are saved in PostgreSQL, history and dashboard show them, another branch cannot
see them, no serial is allocated, and the UI matches the prototype.

## Phase 4 — Admin dashboard and request review

**Tasks**
- [x] Dashboard: Pending Review, Approved / Print Ready, Printing Pending, Verification Pending,
      Dispatched, Received (see D9)
- [x] All Branch Requests: search by number; filter by branch, account type, status
- [x] Review and Details: customer, masked account, history, duplicate warning
- [x] Approve, Return, Reject; reason mandatory for Return and Reject
- [x] Optimistic version check against two Admins deciding at once
- [x] History and audit written with each decision

**API:** `/api/v1/admin/dashboard`, `/api/v1/admin/requests/*`.
**Tables:** existing request, history and audit tables.

**Done when:** Admin sees all branches, Branch Users are refused, transitions are enforced by the
backend, and approval allocates nothing.

## Phase 5 — Global serial control and assignment ledger

**Tasks**
- [x] `SB` and `CA_FAMILY` rows, next serial 101; product-to-group mapping
- [x] Allocator service using one transaction and `SELECT ... FOR UPDATE`
- [x] One ledger row per book; allocation columns immutable, only lifecycle status may change
- [x] Database constraint against overlapping ranges
- [x] Global Serial Control and Allocation History screens
- [x] Concurrency tests on PostgreSQL

**API:** `/api/v1/admin/serial-sequences`. **Tables:** `serial_sequence_controls`,
`serial_assignment_ledger`.

The allocator is built and tested here as a service. Nothing in the app can trigger it until Print Once
arrives in Phase 7, so Allocation History is empty until then.

**Done when:** concurrent tests show no duplicate or overlapping ranges, multiple books get separate
rows, and CA, CC and OD share one counter.

## Phase 6 — Central print queue and cheque preview

**Tasks**
- [x] Print Queue and Print Job Details
- [x] Versioned template, coordinates in millimetres, calibration status
- [x] Account and transaction code configuration, left unconfigured until the bank supplies values
- [x] Overlay builder: field placement, three-up order, sheet count (20→7, 25→9, 50→17, 100→34)
- [x] Preview with clearly marked sample serials and no allocation (see D3)
- [x] Print-data snapshot structure (filled at authorization in Phase 7)
- [x] Production output disabled

**API:** `/api/v1/admin/print-queue`, preview. **Tables:** `cheque_print_templates`,
`cheque_print_code_mappings`.

**Needs:** a stationery reference in `docs/` (none is there now). Measured coordinates need the actual
stationery; until then the layout is marked uncalibrated.

**Done when:** sheet counts, leaf order, blank positions and field sources pass tests, and nothing
production-printable can be produced.

## Phase 7 — Print outcome and physical verification

**Tasks**
- [x] Print Once: allocation, ledger, print job, permanent lock in one transaction
- [x] Restricted, audited output only after commit
- [x] Record physical print outcome
- [x] Verification checklist and PASS / FAIL with verifier, date, remarks
- [x] FAIL or uncertain → `PRINT_EXCEPTION`; range quarantined
- [x] Tests: double click, request replay, failure after commit; no reprint or reset route exists

**API:** `consume-print-authorization`, `print-output`, `record-print-result`, `verify-print`.
**Tables:** `print_jobs`, `print_verifications`, `cheque_books`.

**Blocked for production** until the bank confirms the print-failure rule (D2).

**Done when:** one request can be authorized exactly once and only a PASS makes books dispatchable.

## Phase 8 — Dispatch and branch receipt

**Tasks**
- [x] Select verified books for one destination branch; create dispatch and number
- [x] Slip generated from the ledger; copies marked and logged
- [x] Courier and tracking; mark dispatched
- [x] Branch: My Dispatches, Confirm Receipt, remarks, discrepancy

**API:** `/api/v1/admin/dispatches/*`, `/api/v1/branch/dispatches/*`.
**Tables:** `dispatches`, `dispatch_items`, `dispatch_slips`.

**Done when:** unverified or already dispatched books are refused, slip serials match the ledger, and
only the destination branch can confirm.

## Phase 9 — Audit history and integration

**Tasks**
- [x] Audit History: user, action, module, record, date/time, remarks; search
- [x] Coverage check across login/logout, submission, decisions, allocation, authorization, outcome,
      verification, dispatch, receipt, exceptions
- [x] Navigation and end-to-end integration across all screens
- [x] Remove any remaining mock data

**API:** `/api/v1/admin/audit`.

**Done when:** request-to-receipt works, every important event is traceable, and role and branch
access hold.

## Phase 10 — UAT, defect fixing and deployment preparation

**Tasks**
- [x] Backend, frontend, API integration and Playwright runs
- [x] Branch isolation, serial concurrency, print controls, dispatch and receipt checks; regression
- [ ] Manual UAT checklist; fix reported defects (checklist written; UAT not yet run)
- [x] Production Docker configuration; backup/restore; deployment guide; readiness checklist

**Gates for physical cheque production:** stationery validated, coordinates calibrated, bank-approved
MICR implemented, printer process validated, Bank Operations approval. Production deployment needs
explicit authorization.

---

## Decisions and bank inputs

See `DECISION_LOG.md`. The D-numbers above refer to it.
