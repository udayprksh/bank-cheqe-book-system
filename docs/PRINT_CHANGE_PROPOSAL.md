# Change proposal: reprint until Pass, with Cancel

**Status: approved by the owner and built on 2027-01-01** (decision D18, migration `0015`). The bank's
written confirmation is still needed before production. The text below is the proposal as approved.

## 1. Why

Printers in branch and gramin bank print rooms often fail. Today one failure blocks the serial numbers
and forces a new request. The change lets the same request be printed again with the same numbers.

## 2. Proposed flow

1. **Preview.** As today: sample numbers, masked account, nothing assigned.
2. **Print.** The first print assigns the serial numbers, reserves them for this request and shows the
   cheques.
3. **Print again.** Same numbers, as often as needed.
4. One of two endings:
   - **Pass.** The numbers are locked, printing stops, and the books can be dispatched.
   - **Cancel.** With a reason. The numbers are blocked for good and the branch raises a new request.

Reserved numbers never go to another request, whether the ending is Pass, Cancel or none yet.

## 3. Screens

| Screen | Change |
|---|---|
| Print Job Details | **Print Once** becomes **Print**. The confirmation says the numbers are reserved and that reprints use the same ones |
| Print Verification (one job) | **Print** stays available until Pass or Cancel, with a reminder to destroy bad sheets. Adds the number of prints. **Record Print Outcome** is removed. **Pass** and **Cancel** replace PASS and FAIL |
| Print Verification (list) | No change |

No new screens or menu items. The printer, sheet count and stationery batch fields are removed.

## 4. Rules

- Only Head Office (`ADMIN`) can print, pass or cancel.
- Pass needs at least one print. It keeps the 13 verification checks (see section 10).
- Cancel needs a reason and a confirmation.
- After Pass or Cancel, the database refuses any further print.
- Every print is recorded automatically: who and when.
- Production printing stays disabled, as today.

## 5. Database

No new tables or columns. One migration, `0015`, on `print_jobs`:

| Item | Now | New |
|---|---|---|
| `ck_print_jobs_one_attempt` | `print_attempt_count = 1` | `print_attempt_count >= 1` |
| `protect_print_job` trigger | The count cannot change | The count can only go up, until the outcome is set |

How existing columns are used:

| Column | Use |
|---|---|
| `print_attempt_count` | 1 for the first print, plus 1 for each reprint |
| `output_released_at` | Time of the first print. Later times are in `audit_events` |
| `outcome`, `outcome_recorded_at`, `printed_by` | Set at Pass (`PRINTED`) or Cancel (`FAILED`), by that admin. This is what locks the job |
| `outcome_remarks` | Cancel reason only |
| `sheets_printed`, `print_location`, `stationery_batch_ref` | No longer filled. Kept, so that recorded values are not lost |
| `physical_sheet_count` | Unchanged. The system calculates it |

No change to account permissions. Rolling back `0015` is not possible once any job has been printed
twice, without losing that count.

## 6. Status changes

No new statuses. The existing allowed moves are enough.

| Event | Request | Serial ledger | Cheque books |
|---|---|---|---|
| First print | `PRINT_ATTEMPT_CONSUMED` | `ALLOCATED` | `AUTHORIZED` |
| Reprint | No change | No change | No change |
| Pass | `PRINTED_PENDING_VERIFICATION`, then `PRINT_VERIFIED_APPROVED` | `PRINTED`, then `VERIFIED` | `PRINTED`, then `VERIFIED` |
| Cancel | `PRINT_EXCEPTION` | `VOID` | `EXCEPTION` |

## 7. Server

| API | Change |
|---|---|
| `consume-print-authorization` | Same behaviour: assigns numbers once. A second call is still refused |
| `print-output` | Can be called again until Pass or Cancel. Raises the count and writes `PRINT_OUTPUT_RELEASED` each time |
| `verify-print` | Becomes Pass: records the outcome and the verification together |
| `record-print-result` | Removed |
| New: cancel print | Records the reason, blocks the numbers, writes `PRINT_EXCEPTION` |

Jobs already waiting for verification when the change is installed can still be passed or cancelled.
Finished jobs, including earlier `PRINT_EXCEPTION` ones, stay as they are.

## 8. Risks

- **Extra copies.** Until Pass, an admin can print the same cheques, with the full account number, any
  number of times. The system records each print but cannot tell whether bad sheets were destroyed. The
  bank needs a written procedure for this (open input B6).
- **Unfinished jobs.** A job that is never passed or cancelled stays open and printable.
- **Conflicts with the approved documents.** Master v1.5 says no retry or reprint. The bank should
  confirm this change in writing before production.

## 9. If approved

- Record the decision in `DECISION_LOG.md`, replacing D2's handling and P28, P29 and P30.
- Update the printing rules in `CLAUDE.md`.
- Update `UAT_CHECKLIST.md` (items 14 and 18), `DATABASE_REVIEW.md` and `DEVELOPER_GUIDE.md`.
- Update the tests that assert one print only, and add tests for reprint, Pass, Cancel and the database
  rules. Test the upgrade on a copy of the data first, and back up before migrating.

## 10. For the owner to decide

1. Approve this change, or amend it.
2. Keep the 13 verification checks at Pass (assumed here), or use one confirmation.
3. Whether a second admin must approve a reprint. Assumed **no**.
