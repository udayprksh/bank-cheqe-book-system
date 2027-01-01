# Test Results

## Current position (2027-01-01)

The latest results cover the onboarding tour (decision D21).

| Suite | Latest result | Command (folder) |
|---|---|---|
| Backend | 238 passed, 0 failed, 1 warning | `.venv/bin/python -m pytest` (`backend/`) |
| Frontend | 52 passed; typecheck and build passed | `npm run typecheck && npm test && npm run build` (`frontend/`) |
| End to end | 11 passed | `npm run e2e` (`frontend/`) |

**Upgrade rehearsal (2027-01-01):** on a copy of the development data, `0014` → `0015` → `0014` →
`0015` left print jobs, ledger, requests and the audit count identical, and `alembic check` was clean.
The development database was then backed up
(`~/bank-cheque-backups/dev-before-reprint-0014-20270101T114712Z.dump`) and upgraded. Rolling back is
refused once any job has been printed twice. Not checked: a real printer, a real server upgrade.

**Manual UAT has not been recorded.**

**Outstanding bugs:** no failing tests and no known functional bugs.

**Known issues and gaps**
- At about 1200px wide, the Admin tables need sideways scrolling to show Status and Action. The
  request number also opens the request.
- Backend tests show one deprecation warning about `httpx`.
- The frontend build warns that the script bundle is just over 500 kB.
- The end-to-end database is not emptied between runs; `pytest` empties it.
- Not checked: phone and tablet widths, large request volumes, setup on another machine. There is no CI.
- UAT is outstanding (`UAT_CHECKLIST.md`). All known issues are in `PRODUCTION_READINESS.md`.

## Database hardening — 2027-01-01

| Check | Result |
|---|---|
| Backend: `pytest`, application code holding only `cheque_runtime` rights | 236 passed (63 new), 1 warning |
| Real login as `cheque_runtime`: 22 forbidden statements (triggers, schema, roles, deletes) | All refused |
| Integrity changes attempted as administrator | All refused by the intended rule (messages checked) |
| Frontend: typecheck, tests, build | Passed; 43 tests; bundle size warning |
| End to end, backend running as `cheque_runtime` | 9 passed |
| Copy of development data (from backup): 0007 → 0014 → 0007 → 0014 | Row counts and contents of key tables unchanged; models match |
| Development database upgraded to 0014 | Healthy; application connects as `cheque_runtime`; existing records kept |
| Production-like stack from empty, self-signed certificate: browser run, backup, restore, browser run | Passed; ownership and permissions the same after restore |

**Failed during the work, then fixed**
- The account setup query failed on first run (a placeholder escaping error).
- Six existing tests did things the application account may not do; they now do them as administrator.
- Five end-to-end tests failed because their test customer names held a 13-digit timestamp, which the
  free-text rule refuses. The test data was shortened; the rule was not changed.

**Not tested:** upgrade of a real server, large data volumes, and concurrent load with the new triggers
beyond the existing concurrency tests.

**Development data:** backup taken before the upgrade, outside the repository, in
`~/bank-cheque-backups/`. It predates the Print Once made in the application during this work.

## Phase 10 — 2027-01-01

| Check | Result |
|---|---|
| Backend: `pytest` (adds branch loading, no API docs in production, print job keeps old branch details) | 173 passed, 1 warning (the `httpx` notice) |
| Frontend: typecheck, `npm test`, build | Passed; 43 tests; bundle size warning |
| End to end: `npm run e2e` | 9 passed |
| `npm audit` | 0 vulnerabilities. Python packages were not scanned |
| Fresh clone on the same machine, new database volume | Started, migrated to `0007`, signed in |
| Production stack on this machine, self-signed certificate | Healthy; security headers and Secure cookie present; API docs 404; demo seed refused; a forged client address was ignored |
| Production stack: browser run (submit, approve, Print Once disabled, Admin screens) | Passed with no console errors |
| Backup, then restore on that stack | Later change gone; sequences paused; sessions ended; audit table still append-only |

**Fixed during the phase**
- Branches could only be loaded by the demo seed, so production had no way to add them.
- The production security policy blocked a code-generation probe by the validation library (harmless,
  now switched off).
- Two production services built the same image, and a restore rebuilt the application.

**Limits of this testing**
- Nothing was deployed. No real certificate, Linux server or bank network was used.
- The restore was tried on a very small database.
- HTTP to HTTPS redirect was checked on a non-standard port only.

## Phase 9 — 2027-01-01

| Check | Result |
|---|---|
| Backend: `pytest` (adds trace from submission to receipt, refused Print Once, exceptions, search, paging, no account data, Admin only, no write route) | 164 passed, 1 warning (the `httpx` notice) |
| Frontend: typecheck and build | Passed, with the bundle size warning |
| Frontend: `npm test` | 43 passed |
| End to end: `npm run e2e` (the dispatch run now ends by finding its steps in Audit History) | 9 passed |
| Docker: rebuild (no new migration) | Healthy; unsigned audit call refused with 401 |
| Screens: Audit History, from an end-to-end screenshot | Checked at desktop width |

**Fixed during the phase:** the first audit query failed on the user lookup; long remarks ran off the
screen.

**Limits of this testing**
- Search speed with a large audit table was not measured.
- Events written before this phase lack the request list on dispatch events, so a request-number search
  does not find those.

## Phase 8 — 2027-01-01

| Check | Result |
|---|---|
| Backend: `pytest` (adds ledger serials, unverified and dispatched books refused, one branch, handover, receipt, other-branch refusal, discrepancy, slip copies, database protection, simultaneous dispatch) | 157 passed, 1 warning (the `httpx` notice) |
| Frontend: typecheck and build | Passed, with the bundle size warning |
| Frontend: `npm test` | 41 passed |
| End to end: `npm run e2e` (adds verification to dispatch, slip copies and branch receipt) | 9 passed |
| Docker: rebuild with migration `0007` on the existing database | Healthy |
| Screens: Dispatch Management, Dispatch Slip and Confirm Receipt, from end-to-end screenshots | Checked at desktop width |

**Fixed during the phase**
- The new end-to-end test looked for a heading the popup does not have.
- The new simultaneous-dispatch test reused a stale user object and failed; the test now loads it
  afresh. Marking as dispatched now sets the user before the status, to avoid the same ordering trap.

**Limits of this testing**
- The slip was not printed on paper. A one-book slip was one A4 page as a PDF; long slips were not
  checked.
- The discrepancy flow is covered by backend and component tests, not end to end.

## Phase 7 — 2027-01-01

| Check | Result |
|---|---|
| Backend: `pytest` (adds Print Once once only, rollback, paused and production refusal, single output release, outcome, verification, quarantine, database protection, simultaneous clicks, no reprint route) | 139 passed, 1 warning (the `httpx` notice) |
| Frontend: typecheck and build | Passed |
| Frontend: `npm test` | 36 passed |
| End to end: `npm run e2e` (adds Print Once to PASS, reload, and a 7-page print of 7 sheets) | 8 passed |
| Docker: rebuild with migration `0006` on the existing database | Healthy |
| Browser: Print Once dialog | Opened and cancelled; nothing was consumed in the development database |

**Fixed during the phase**
- The first print stylesheet would have printed a blank page. The end-to-end test caught it.
- The serial control end-to-end test assumed no serials had ever been allocated.

**Limits of this testing**
- Nothing was printed on paper or on cheque stationery. The layout is not calibrated.
- The application cannot stop the browser's own print menu, screenshots or copying while the output
  is on screen.
- The rule for a failed print (D2) is still unconfirmed by the bank.

## Phase 6 — 2027-01-01

| Check | Result |
|---|---|
| Backend: `pytest` (adds sheet counts, leaf order, blank positions, field sources, unconfigured codes, masked preview, no allocation, access, no print action) | 119 passed, 1 warning (the `httpx` notice) |
| Frontend: typecheck and build | Passed |
| Frontend: `npm test` | 32 passed |
| End to end: `npm run e2e` (adds approval to preview, and hidden when printing) | 7 passed |
| Docker: rebuild with migration `0005` on the existing database | Healthy |
| Browser: Print Queue, details and preview | Checked |

**Fixed during the phase:** the new end-to-end test could create the same account number as another
test, which raised the duplicate warning and failed two tests.

**Limits of this testing**
- The layout is a schematic. Nothing was measured or printed, because there is no stationery reference.
- Hiding the preview from printing does not stop screenshots or copying.

## Phase 5 — 2027-01-01

| Check | Result |
|---|---|
| Backend: `pytest` (adds ranges, shared `CA_FAMILY` counter, rollback, database refusal of edits, deletes, backward moves and overlaps, pause/resume, access, simultaneous allocations) | 106 passed, 1 warning (the `httpx` notice) |
| Frontend: typecheck and build | Passed |
| Frontend: `npm test` | 28 passed |
| End to end: `npm run e2e` (adds pause and resume) | 6 passed |
| Docker: rebuild with migration `0004` on the existing database | Healthy |
| Browser: Global Serial Control at desktop width | Checked; nothing was paused |

**Fixed during the phase:** a foreign key name was longer than PostgreSQL allows.

**Limits of this testing**
- Nothing in the app can allocate until Phase 7, so allocation is tested by calling the service
  directly, and the history table with rows is tested only with sample data.
- Concurrency was tested with 12 simultaneous allocations on one machine, not under sustained load.

## Phase 4 — 2027-01-01

| Check | Result |
|---|---|
| Backend: `pytest` (adds Admin access, filters, transitions, reasons, audit, duplicates, dashboard, two simultaneous decisions) | 85 passed, 1 warning (the `httpx` notice) |
| Frontend: typecheck and build | Passed |
| Frontend: `npm test` | 24 passed |
| End to end: `npm run e2e` (includes return → correct → resubmit → approve) | 5 passed |
| Docker: rebuild (no new migration) | Healthy; no errors in the backend log |
| Browser: Admin dashboard, All Branch Requests and review popup | Checked; no decision was made |

**Changed during the phase:** the request number now opens the request, because the View button can be
off-screen in the wider Admin tables.

**Limits of this testing**
- "No serials allocated" holds because no serial tables exist yet. It is tested again in Phase 5.
- Printing, verification, dispatch and receipt counts were tested by setting statuses directly.
- Large request volumes, and phone and tablet widths, were not checked.
- The browser check left the sample request `CBR-2027-000001` in `UNDER_REVIEW`.

## Phase 3 — 2027-01-01

| Check | Result |
|---|---|
| Backend: `pytest` (adds submission, validation, encryption, branch isolation, duplicates, dashboard, resubmission, append-only history) | 63 passed, 1 warning (the `httpx` notice) |
| Frontend: typecheck and build | Passed |
| Frontend: `npm test` | 17 passed |
| End to end: `npm run e2e` (own servers, test database) | 4 passed |
| Docker: migration `0003` on the existing database | Applied; no errors in the backend log |
| Browser: new request, history, details and dashboard compared with the prototype | Layout matches |

**Fixed during the phase:** link buttons were underlined and the search box cut off its hint.

**Limits of this testing**
- Returning a request is an Admin action from Phase 4. Correct-and-resubmit is tested by setting the
  status directly, so it cannot yet be tried by hand.
- Phone and tablet widths were not checked.
- Dispatch and receipt screens are empty until Phase 8.
- The browser check added one sample request (`Sample Customer`) to the development database.

## Phase 2 — 2027-01-01

| Check | Result |
|---|---|
| Backend: `pytest` (auth, sessions, lockout, roles, branch scope, audit immutability, migrations, reference data) | 36 passed, 1 warning (the `httpx` notice from Phase 1) |
| Frontend: typecheck and build | Passed |
| Frontend: `npm test` | 9 passed |
| End to end: `npm run e2e` against the Docker stack | 3 passed |
| Docker: migration `0002` on the existing Phase 1 database | Applied |
| Docker: backend restart | Demo data not duplicated |
| Command line: deactivate and reactivate a user; demo seed with `APP_ENV=production` | Worked; seed refused |
| Browser: login, both dashboards, logout compared with the prototype | Layout and menus match |

**Fixed during the phase:** four access tests first used routes outside the cookie's `/api` path.

**Limits of this testing**
- No business records exist yet, so branch isolation is tested through test-only routes. Isolation of
  real records is tested in Phase 3.
- Phone and tablet widths were not checked.

## Phase 1 — 2027-01-01

Environment: macOS, Python 3.13, Node 24, PostgreSQL 16 in Docker.

| Check | Result |
|---|---|
| Backend: `pytest` (health, database health, errors, migration up/down/up) | 8 passed, 1 warning |
| Frontend: `npm run typecheck` | Passed |
| Frontend: `npm test` (Vitest, 3 runs) | 3 passed each run |
| Frontend: `npm run build` | Passed |
| End to end: `npm run e2e` (Chromium, backend and frontend run locally) | 1 passed |
| Docker: build and start from an empty database volume | All three services came up |
| Docker: migration at `0001`, test database created | Confirmed |
| Docker: frontend-to-API-to-database call through `localhost:5173` | HTTP 200 |
| Docker: database stopped, then restarted | 503 with standard error, then 200 |

**Warning:** Starlette says its test client's use of `httpx` is deprecated in favour of `httpx2`. Tests
pass. `httpx` is kept because it is in the approved stack.

**Fixed during the phase:** one Vitest test asserted before the second status had loaded.

**Not tested:** a setup from a fresh clone on another machine. There is no CI pipeline; none is in the
Phase 1 tasks.

## Stationery scan on the preview (D19), 2027-01-01

Frontend typecheck passed, 44 unit tests passed, build passed (bundle-size warning), 9 end-to-end tests
passed. Checked by screenshot: sample preview and released output show the scan; the browser print
view shows the data without it. The paint-out of the red notes was refined after these runs (image
only). Not tested: a real printer or real stationery.

**Print view matches the screen (later on 2027-01-01):** typecheck, 44 unit tests, build and the
end-to-end tests passed. An A4 PDF of the output had 7 pages for 20 leaves, with the data in the
on-screen places and no scan. Not tested: a real printer or real stationery.

## Print Verification list actions (D20), 2027-01-01

Frontend typecheck passed, 47 unit tests passed, build passed, end-to-end tests passed (the dispatch
test now prints and passes from the list). The Verify popup was checked by screenshot. Backend
unchanged and not re-run. Not tested: a real printer.

## Session removed during a request, 2027-01-01

A request that raced with logout returned 500; it now returns 401. Backend: 239 passed, 1 warning.

## Onboarding tour (D21), 2027-01-01

Frontend typecheck passed, 52 unit tests passed (5 for the tour), build passed (bundle-size warning),
11 end-to-end tests passed (2 new, one per role: no write requests and every step inside the window;
the Branch one also covers keyboard, page behind not reachable, hidden in print view and not offered
again). Checked on screen at about 1200px wide: Branch steps 1, 2 and 7, Admin steps 6 and 9. Backend
unchanged and not re-run. Not tested: phone and tablet widths, a screen reader.
