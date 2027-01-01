# Database Review against Master v1.5, Section 10

Reviewed 2027-01-01 at migration `0007`. **Corrections approved by the owner the same day and applied**:
see section 9. Sections 2–8 describe the database as reviewed, before the changes.

**Checked:** `backend/app/infrastructure/models.py`, migrations `0001`–`0007`, the live catalogue
(columns, keys, constraints, indexes, triggers, sequences, role), the application code that writes
serials, print jobs, dispatches and audit events, and the backend tests. `alembic check` reports no
difference between the models and the database. Backend tests: 173 passed, 1 warning. The issues in
section 7 come from reading the definitions; no test writes were made to demonstrate them.

## 1. Summary

- 15 of the 17 tables in Section 10 exist. The two missing ones follow approved decisions.
- The ten rules asked about are met in normal application use. Several depend on application code only,
  not on the database.
- The most serious gap: the application connects as a PostgreSQL **superuser**, which can switch off
  every trigger protection.

## 2. Table inventory

| Table | Purpose | Migration | In Section 10 |
|---|---|---|---|
| `users` | Logins and roles | 0002 | Yes |
| `branches` | Branch Master | 0002 | Yes |
| `cheque_book_requests` | Requests | 0003 | Yes |
| `request_history` | Status changes | 0003 | Yes |
| `serial_sequence_controls` | The two counters | 0004 | Yes |
| `serial_assignment_ledger` | Serial range per book | 0004 | Yes |
| `print_jobs` | One-time authorization and outcome | 0006 | Yes |
| `print_verifications` | PASS/FAIL | 0006 | Yes |
| `cheque_books` | Physical book status | 0006 | Yes |
| `dispatches` | Parcels | 0007 | Yes |
| `dispatch_items` | Books in a parcel | 0007 | Yes |
| `dispatch_slips` | Printed slip copies | 0007 | Yes |
| `audit_events` | Audit trail | 0002 | Yes |
| `cheque_print_templates` | Layout versions | 0005 | Yes |
| `cheque_print_code_mappings` | Bank codes (empty) | 0005 | Yes |
| `cheque_book_products` | Account type and leaf options | 0002 | **No** |
| `roles` | `BRANCH`, `ADMIN` | 0002 | **No** |
| `user_sessions` | Signed-in sessions | 0002 | **No** |
| `alembic_version` | Migration bookkeeping | Alembic | **No** |

## 3. Missing tables

| Table | Master | Why absent | Assessment |
|---|---|---|---|
| `request_attachments` | Evidence files, "if enabled" | Decision D6: no attachments | Correct. Adding it also needs file storage, scanning and retention rules |
| `serial_sequence_adjustments` | Append-only log of forward adjustments | Decision D7: pause/resume only | Correct today, but there is then **no approved way to move a counter forward**, for example after a restore (`DEPLOYMENT.md`). Recommend reconsidering D7 |

## 4. Additional tables

| Table | Justification | Notes |
|---|---|---|
| `cheque_book_products` | Holds which account type and leaf count is offered, with an `active` switch | 16 rows, all active. Requests are checked against it in code; no foreign key. It repeats the type and leaf checks on requests. Keep |
| `roles` | Foreign key target for `users.role_code`. Master shows `role` as a column | Two rows. The `users` check ties `BRANCH` to a branch. Keep |
| `user_sessions` | Server-side sessions (choice P1, approved). Only a hash of the token is stored | Rows are deleted at logout, which is intended. No clean-up of abandoned rows was seen. Keep |
| `alembic_version` | Records the applied migration | Required |

## 5. Column-level differences

Tables not listed have all the Section 10 fields.

| Table | Master | Implemented | Assessment |
|---|---|---|---|
| `users` | `role`, `active`, `password_hash/identity_subject` | `role_code`, `status` (ACTIVE/INACTIVE/LOCKED), `password_hash`; adds `full_name`, `failed_login_count` | Acceptable. `identity_subject` needed only with SSO |
| `branches` | `micr_code` required for printing branches | Nullable; no "enabled for printing" flag | **Gap** before production |
| `cheque_book_requests` | `reason` | `remarks` | Renamed |
| | | Adds `account_last4`, `authorization_reference` | Acceptable |
| `serial_sequence_controls` | `id`, `supported_account_types` | `sequence_group` is the key; types are fixed in code and in a ledger check | Acceptable |
| `print_jobs` | `printed_at` | `outcome_recorded_at` | It is when the outcome was entered, not when paper printed |
| | `locked_at`, `lock_reason` | Absent; `authorization_consumed_at` serves as lock time | Minor difference |
| | `print_attempt_count <= 1` | `= 1` | Stricter |
| | | Adds `customer_name_snapshot`, `leaves_per_book`, `output_released_at`, `sheets_printed`, `stationery_batch_ref`, `outcome_remarks` | Needed for single release and outcome |
| `dispatches` | `request_id` | Absent | Approved D13: several requests per dispatch |
| | `courier_reference` | `courier_name`, `tracking_no`, `mode` | Acceptable |
| | | Adds `slip_no`, address snapshot, dispatch, discrepancy and receipt columns, `version` | Acceptable |
| `dispatch_slips` | `slip_no UNIQUE` | On `dispatches`; this table has one row per printed copy | Structural difference; copies share the number |
| | `generated_from_ledger_at`, `generated_by` | Absent; `dispatches.created_at/by` is the nearest | Minor gap |
| `audit_events` | IP/device context | `ip_address` only | **Gap:** no device information |
| `cheque_print_templates` | Leaf regions, field coordinates | `leaf_regions_json`, `field_coordinates_json`; adds `calibration_status` | Acceptable; empty until B2 |

## 6. The ten rules

"Database" means a constraint or trigger enforces it; "Code" means only the application does.

| Rule | Result | Enforced by | Limit |
|---|---|---|---|
| Only `SB` and `CA_FAMILY` | Met | Database: primary key, check, no delete | "Active" means not paused, so a pause leaves a group with no active row |
| No branch-specific sequence | Met | Database: no `branch_id` in the controls table | — |
| One ledger row per book | Met | Database: unique (`request_id`, `book_sequence`), no overlap, no delete | That the number of rows equals `book_count` is code only |
| At most one print job per request | Met | Database: unique `request_id` | — |
| Print Once lock cannot be reset | Met | Database: `CHECK (print_locked)`, immutable columns, no delete | Superuser can disable |
| Verification separate from authorization | Met | Separate table, route and audit event | The same Admin may do both (approved D10) |
| Dispatch items reference the ledger | Met | Database: foreign key, unique | Nothing ties the item's book, ledger row and snapshot serials to each other |
| Slips generated from ledger data | Met | Code: slip reads the ledger; no serial input | — |
| Account numbers encrypted and masked | Met, with a gap | AES-256-GCM; keyed hash; last 4 digits; masked in ledger, screens and slips; full only in the single print output | Free-text fields (remarks, reference, reasons, comments) are not screened and could hold a typed account number. No key version column, so no rotation. `customer_name` is plain text |
| Audit records retained | Met, with a gap | Database: append-only trigger; no delete route | Superuser can disable; `alembic downgrade` or a restore removes records; no retention period set |

**Audit coverage (AUD-01):** create, submit, approve, allocate, print, verify, dispatch, receipt and
exception events are recorded, as is release of the full account number. **Viewing** a request or ledger
is not recorded.

## 7. Relationship and constraint issues

No route in the application was found that causes these. They matter for direct database access or future code.

| ID | Issue | Severity |
|---|---|---|
| R1 | `cheque_app` is a superuser (checked on the development database; the production Compose creates its user the same way). It can disable triggers and change anything | **High** |
| R2 | `cheque_books` has no protection trigger: status, verification and dispatch links can be changed; a book not yet dispatched can be deleted | High |
| R3 | Ledger `allocation_status` can move backwards, for example `RECEIVED` to `ALLOCATED`. Only `VOID` is permanent | Medium |
| R4 | Request `account_type`, account number, branch and quantities can be changed after serials exist | Medium |
| R5 | Ledger `branch_id` and `account_type` need not match the request's | Medium |
| R6 | `dispatch_items`: book, ledger row and serial snapshots need not agree; the book's branch need not match the dispatch's | Medium |
| R7 | Dispatch of unverified books is blocked by code only | Medium |
| R8 | `print_verifications.request_id` need not match the print job's request | Low |
| R9 | The database accepts a ledger range above the counter, or a gap in the sequence | Low (gaps and overlap are handled by the locked allocator) |
| R10 | Code mapping periods for one account type can overlap among inactive rows | Low |
| R11 | No index on `cheque_books` (`request_id`, `print_job_id`, `dispatch_id`), `dispatches.branch_id`, ledger `branch_id`, `audit_events` (`entity_id`, `actor_id`), request `status` | Low; matters with volume |

## 8. Recommended corrections

Each would be a new migration (no edits to applied ones), with tests. In this order:

| No. | Correction | Fixes | Needs |
|---|---|---|---|
| 1 | Separate database roles: an owner for migrations, and a non-superuser application role with only the rights it needs (no delete on records, no trigger control) | R1 | Deployment change |
| 2 | Triggers on `cheque_books`: forward-only status, fixed links once set, no delete | R2 | Approval |
| 3 | Forward-only transitions for ledger `allocation_status` | R3 | Approval |
| 4 | Freeze request business columns once serials are allocated | R4 | Approval |
| 5 | Consistency checks (composite keys or triggers) for ledger, dispatch items and verifications | R5–R8 | Approval |
| 6 | Add the indexes in R11 | R11 | Approval |
| 7 | Require `micr_code` for branches that print; add the flag | Branch gap | Bank MICR format (B3) |
| 8 | Reject long digit runs in free text, or decide the risk is acceptable | Account gap | Owner decision |
| 9 | `serial_sequence_adjustments` with a forward-only Admin action | Missing table | Change to D7 and a bank rule |
| 10 | Device information on audit events; `locked_at`, `lock_reason`, `generated_at/by` | Column gaps | Decide if required |
| — | `request_attachments` | — | Not recommended unless D6 changes |

Also set retention periods and key rotation when the bank states them. Correction 1 gives the largest
gain, and corrections 2–5 only protect fully once it is done.

## 9. Corrections applied (2027-01-01), approved by the owner

### Database accounts

| | Before | After |
|---|---|---|
| Application connects as | `cheque_app`: superuser, create database and role, bypass RLS, owner of all tables | `cheque_runtime`: none of these, owns nothing, member of no role |
| Migrations run as | `cheque_app` | `cheque_owner`: not a superuser; owns the database, schema, tables and functions |
| `cheque_app` | Used by everything | Still a superuser (PostgreSQL does not allow the first account to be demoted). Account setup and backups only; the backend does not receive its password |
| Schema changes, triggers, `session_replication_role`, temporary tables | Allowed | Refused to `cheque_runtime` |

Rights of `cheque_runtime`, set after every migration run (`infrastructure/db_permissions.py`):

| Rights | Tables |
|---|---|
| Read | `alembic_version`, `roles`, `cheque_book_products`, `cheque_print_templates`, `cheque_print_code_mappings` |
| Read, add | `audit_events`, `request_history`, `print_verifications`, `dispatch_items`, `dispatch_slips` |
| Read, add, change | `branches`, `users`, `cheque_book_requests`, `print_jobs`, `cheque_books`, `dispatches` |
| Read, add, change, delete | `user_sessions` |
| Read, change | `serial_sequence_controls` |
| Read, add, change `allocation_status` only | `serial_assignment_ledger` |

No delete on records and no truncate. Sequences: use only, no reset.

### New migrations

| Migration | Adds | Review item |
|---|---|---|
| `0008_cheque_book_protection` | `cheque_books`: no delete; fixed request, serial and job; links set once; forward-only status; VERIFIED needs a PASS; dispatch of own branch | R2, R7 |
| `0009_ledger_lifecycle` | New ledger rows match the request's branch and type; status only moves forward | R3, R5 |
| `0010_freeze_allocated_requests` | Number, branch, name, account fields, type, books and leaves fixed once serials exist | R4 |
| `0011_dispatch_integrity` | A dispatch item matches a verified book, its ledger row, serials, dispatch and branch | R6, R7 |
| `0012_verification_integrity` | Verification names the print job's request | R8 |
| `0013_print_job_needs_micr` | A print job carries the branch's MICR code | MICR |
| `0014_lookup_indexes` | Eight indexes | R11 |

No applied migration was edited, and no table was added, dropped or recreated.

### Service and API
- Later change (decision D18, migration `0015`): `print_attempt_count` may now be 1 or more and only
  goes up; the job closes when Pass or Cancel sets the outcome. This replaces the single output
  release described above.
- Print Once is refused, with nothing consumed, when the branch has no MICR code; the print job screen
  shows why. Nothing derives it from the IFSC.
- Account numbers are refused in names, remarks, references, reasons, comments and notes (choice P47).

### Still open
- `cheque_app` and `cheque_owner` can disable the protections. All passwords sit in one `.env` on the
  server. Custody is a bank matter.
- R9 (range above the counter) and R10 (overlapping inactive code periods): not requested, unchanged.
- The database does not check that the number of ledger rows equals `book_count`.
- A MICR code cannot be marked "approved"; presence is the test (P49).
- Numbers shorter than 9 digits are caught only at submission, and only the request's own. Text already
  stored was not scanned.
- Device information, `locked_at`, `lock_reason` and slip `generated_by/at` were not added.

## 10. Audit retention and key rotation (reviewed, not built)

**Audit retention.** Records are kept indefinitely. The bank must state: how long audit events, history,
slips and backups are kept; whether they are archived or copied off the server; who may read them; and
how deletion at the end of retention is authorised. Removing records needs the owner account and a
migration. Append-only triggers do not protect against a restore or the administrator.

**Encryption-key rotation.** Not built. Stored values carry no key version, and `account_no_hash` uses a
second key that also appears in the ledger, which cannot be changed. Rotation would need: a key version
on each encrypted value; decryption with old and new keys during the change; a re-encryption run by the
owner account, with the request freeze lifted for that run; and a rule for old hashes in the ledger,
which should stay as historical references. The bank must state the rotation period, key custody and
what happens after a suspected disclosure.
