# Decision Log

Signed-off choices that settle gaps or conflicts between the sources. A decision recorded here wins over
the source documents. Change one only with the owner's approval, and add the date.

## Approved on 2027-01-01 (owner, with the 10-phase backlog)

| ID | Topic | Conflict or gap | Decision | Phase |
|---|---|---|---|---|
| D0 | Development sequence | The Plan v1.1 has phases 0–11 | The 10 phases in `BACKLOG.md` are authoritative. No features beyond the approved prototype and Master v1.5 | All |
| D1 | Draft requests | Master has DRAFT; prototype submits directly | No DRAFT. Returned requests can be corrected and resubmitted | 3 |
| D3 | Preview serials | Serials exist only after Print Once (Phase 7) | Phase 6 preview uses marked sample serials and allocates nothing | 6 |
| D4 | Duplicate open request | Master: warn Admin. Prototype: block | Warn; Admin may approve with a reason | 3, 4 |
| D5 | Books per request | Master silent; prototype allows 1–20 | 1–20 | 3 |
| D6 | Attestation | In Master; absent from prototype | Mandatory checkbox and optional reference text; no attachments | 3 |
| D7 | Sequence control | Prototype has pause/resume; Master also allows bank-authorized forward adjustment | Pause/resume only | 5 |
| D8 | Help & Guidelines | In prototype, not in the phase list | Static page; no retry wording | 3 |
| D9 | Admin dashboard counts | Two counts were undefined | Print Ready = approved, not authorized. Printing Pending = authorized, outcome not recorded | 4 |
| D10 | Verifier separation | Separate Admin recommended, not mandated | Same Admin allowed; both names recorded | 7 |
| D11 | Reports | SOW and Master include reports | No Reports module. The SOW needs a change note | All |
| D12 | Prototype | File name and on-screen "v1.0" differ from "v2" | `docs/cheque_book_management_prototype.html` is the approved prototype | All |

## Implementation choices in Phase 2, accepted with the Phase 2 approval on 2027-01-01

| ID | Choice |
|---|---|
| P1 | Server-side sessions in an HttpOnly, SameSite=Strict cookie (adds a `user_sessions` table) |
| P2 | Account locks after 5 wrong passwords; unlocked from the command line |
| P3 | Session ends after 30 idle minutes or 8 hours |
| P4 | Passwords: minimum 8 characters, hashed with scrypt |
| P5 | One login error message for wrong, locked and inactive accounts |
| P6 | Users of an inactive branch cannot sign in |

The bank's own password, MFA and session standards replace P2–P4 when supplied.

## Implementation choices in Phase 3, accepted with the Phase 3 approval on 2027-01-01

| ID | Choice |
|---|---|
| P7 | Dashboard cards: Printed = verified; Submitted / Pending = anything submitted and not yet verified. Returned, rejected and exception requests count in Total only |
| P8 | Request number `CBR-<year>-<6 digits>`, one running number for the bank, year in Indian time |
| P9 | History search matches account numbers by last 4 digits only; it filters in the browser and has no paging |
| P10 | A possible duplicate is accepted, then flagged. A branch is told only about its own branch's requests |
| P11 | Account numbers use AES-256-GCM with keys from the environment (adds the `cryptography` package) |
| P12 | Details open in a popup as in the prototype. Correcting a returned request has its own page, which the prototype lacks |

## Implementation choices in Phase 4, accepted with the Phase 4 approval on 2027-01-01

| ID | Choice |
|---|---|
| P13 | "All Branch Requests" is a new menu item; the phase list asks for the screen but the prototype has no such item |
| P14 | It also filters by submission date, as Master ADM-01 requires |
| P15 | Opening a review marks the request `UNDER_REVIEW`. Approval records `APPROVED`, then `PRINT_READY` |
| P16 | Approval needs a "I have reviewed" tick. The Master asks for a review checklist but lists no items |
| P17 | Head Office sees only the last 4 account digits during review. If reviewers need the full number, add a reveal that is audited each time |
| P18 | A branch sees return and reject reasons, not other Head Office reasons |
| P19 | Admin lists have no paging |

## Implementation choices in Phase 5, accepted with the Phase 5 approval on 2027-01-01

| ID | Choice |
|---|---|
| P20 | Pause and resume each need a reason, which is audited. The prototype has no reason field |
| P21 | Allocation History is a section of Global Serial Control, as the prototype has one menu item. No filters or paging |
| P22 | The counter is labelled "Last Allocated Serial" (Master), not the prototype's "Last Approved Serial", and the prototype's retry wording is left out |

## Implementation choices in Phase 6, accepted with the Phase 6 approval on 2027-01-01

| ID | Choice |
|---|---|
| P23 | The preview shows the account number masked. The full number appears only in the restricted output after Print Once |
| P24 | Preview cheque numbers read `SAMPLE-0001` and so on, never a number that could be a serial |
| P25 | With no stationery reference, the template has no dimensions or coordinates and the preview is a schematic, not to scale |
| P26 | The queue follows Master v1.5 (approved requests, no job until Print Once), not the prototype's job list with retries. The sample preview is hidden when the browser prints |

## Implementation choices in Phase 7, accepted with the Phase 7 approval on 2027-01-01

| ID | Choice |
|---|---|
| P27 | Outside production, Print Once works although the template is uncalibrated and codes are unset, and the output is marked `TEST ONLY`. With `APP_ENV=production` it is refused before anything is consumed |
| P28 | The print output is released once. Leaving or reloading the page loses it, and the print is then recorded as failed or uncertain, which quarantines the serials |
| P29 | Print Now works once. The browser's own print menu cannot be blocked; print-room procedure must cover it |
| P30 | A failed or uncertain outcome goes straight to `PRINT_EXCEPTION` with the ranges `VOID`. "Printed" needs the exact sheet count. The print time is the time the outcome is recorded |
| P31 | No replacement process is built. A new request for the same account and product warns as a duplicate and names the exception request |

## Approved on 2027-01-01 (owner, at the start of Phase 8)

| ID | Topic | Conflict or gap | Decision | Phase |
|---|---|---|---|---|
| D13 | Requests per dispatch | Master's table gives a dispatch one `request_id`; prototype and backlog select books per branch | One dispatch may hold several requests of one branch. `dispatches` has no `request_id` | 8 |
| D14 | Splitting a request | Not specified | All books of a request go in one dispatch | 8 |
| D15 | Discrepancy | Master: open and investigate; no way to close it | The branch reports it instead of confirming. The dispatch stays unreceived until the branch confirms receipt with remarks | 8 |

## Implementation choices in Phase 8, accepted with the Phase 8 approval on 2027-01-01

| ID | Choice |
|---|---|
| P32 | A prepared dispatch cannot be cancelled and books cannot be removed from it. The prototype has neither action |
| P33 | Slip number `DS-<year>-<number>` is fixed per dispatch. Each print is logged as a copy; copy 2 onwards is marked DUPLICATE COPY. The slip is left out of the browser's own print menu unless a copy was just logged, but the browser cannot be fully controlled |
| P34 | Courier, tracking number and remarks are optional. Handover details cannot change once dispatched |
| P35 | A branch sees a dispatch only after it is marked dispatched, and cannot print the slip |
| P36 | A request stops at `RECEIVED`. `COMPLETED` is never set: the Master leaves who completes it to bank policy |
| P37 | A branch can report one discrepancy per dispatch |

## Implementation choices in Phase 9, accepted with the Phase 9 approval on 2027-01-01

| ID | Choice |
|---|---|
| P38 | Audit History shows 100 events at a time with "Show older events". Search covers action, module, user, record and request number. No date filter or export |
| P39 | Remarks show the reason and a few details (request, outcome, serials, copy number). Before/after data, IP address and correlation ID are stored but not shown |
| P40 | Added events: `PRINT_ONCE_REFUSED` (repeated or failed Print Once, including failed allocation) and `PRINT_EXCEPTION`. Refusals of other actions are not recorded, apart from access denials |
| P41 | Reading the audit history is not itself audited |

## Implementation choices in Phase 10, awaiting owner confirmation

| ID | Choice |
|---|---|
| P42 | Production is one server with Docker Compose and nginx (`nginx:stable-alpine`, download approved by the owner on 2027-01-01). Hosting is not yet chosen |
| P43 | Branch Master is loaded and updated from a CSV file by `load-branches`. Nothing is deleted |
| P44 | Backup is a `pg_dump` file. A restore pauses both serial sequences and ends all sessions |
| P45 | API documentation is not served in production |

## Approved on 2027-01-01 (owner, after `DATABASE_REVIEW.md`)

| ID | Decision |
|---|---|
| D16 | Harden the database: restricted application account and separate owner, integrity triggers, indexes. Print Once needs a branch MICR code, in every environment. Account numbers are refused in free text |
| D17 | `request_attachments` and `serial_sequence_adjustments` stay deferred (D6, D7). `cheque_book_products`, `roles` and `user_sessions` stay |

## Approved on 2027-01-01 (owner, `PRINT_CHANGE_PROPOSAL.md`)

| ID | Decision |
|---|---|
| D18 | A request is printed again with the same serials, as often as needed, until Pass or Cancel. Pass locks the numbers. Cancel needs a reason and blocks them. Pass keeps the 13 checks; no second admin approves a reprint. Printer, sheet count and stationery batch are no longer recorded. Replaces the v1.5 rule of no reprint (D2) and choices P28, P29 and P30 |
| D19 | On screen, the sample preview and the released output are shown on a scan of the stationery (`docs/cheque-book-format.jpeg`, red notes painted out). The scan is never printed. The printed data takes the same places as on screen, one sheet to a page with no margin, on the owner's report that print view differed. These places are not calibrated print coordinates |
| D20 | Print Verification list has icon actions: Print (after a confirmation), Verify (popup with the 13 checks, Pass and Cancel Print) and Open Job. The prototype shows only Open Job here |
| D21 | A guided onboarding tour for both roles. Not in the prototype, Master v1.5 or the SOW, so the SOW needs a change note. A new user is offered it on the dashboard; "Take the tour" in the top bar replays it. It only highlights and explains, holds no customer data and is not printed. No new library. "Already seen" is kept in the browser per username, so another computer offers it again |

## Implementation choices in database hardening, accepted with its approval on 2027-01-01

| ID | Choice |
|---|---|
| P46 | `cheque_app`, PostgreSQL's built-in first account, cannot lose superuser. It stays as administrator; the application uses `cheque_runtime` and migrations use `cheque_owner` |
| P47 | Free text is refused if it holds 9 or more digits in a row, or digits in groups of four, and at submission if it holds the request's own account number. Tracking number, stationery batch and print location are not screened |
| P48 | The customer name is frozen with the account details once serials are allocated |
| P49 | Any non-empty Branch Master MICR code counts as approved until the bank gives a format or approval step |

## Open: needs the bank or business owner

| ID | Topic | Current handling | Blocks |
|---|---|---|---|
| D2 | Written confirmation of D18 (reprint until Pass). Master v1.5 says no retry or reprint | D18 is built on the owner's instruction | Production printing |
| B1 | Serial format and opening values (101 assumed) | Use 101 in non-production | Production use |
| B2 | Stationery, dimensions and coordinates | Template marked uncalibrated. No stationery reference was supplied for Phase 6, so nothing is positioned in millimetres | Phase 6 layout; production printing |
| B3 | MICR encoding, ink and equipment | Not implemented until specified | Production printing |
| B4 | Account and transaction code mappings | Left unconfigured | Production printing |
| B5 | Printer and print-room procedure | None | Production printing |
| B6 | Failed-sheet quarantine and destruction procedure | None | Production printing |

## Open: needs the owner

| ID | Topic | Current handling |
|---|---|---|
| O1 | The GitHub repository is public and tracks the bank documents in `docs/` and `project-details/`, including cheque slip images and a WhatsApp image (not opened by Claude) | Raised on 2027-01-01; no decision yet. Since Phase 10 it also publishes the list of security gaps in `PRODUCTION_READINESS.md`. Make the repository private if any of this is confidential or real |
| O2 | Stationery reference for layout and calibration (see B2) | A scan was supplied on 2027-01-01 and is used on screen only (D19). Measured coordinates and calibration are still open |
| O3 | Phase 10 approval, choices P42–P45, and UAT | Awaiting the owner |
| O4 | UAT-23 expects a backward serial reset to be rejected and logged. There is no reset route, and a direct database attempt is refused but not logged | Accept, or raise a change request |
| O5 | Merge `phases-1-4` into `main` | Not done; only on the owner's instruction |

## Working agreements

- Each phase needs the owner's approval to start. Approving a phase also accepts its listed choices.
- Commit and push only when the owner asks. Leave `.DS_Store` out.
- `phases-1-4` is not merged into `main` unless the owner asks.
