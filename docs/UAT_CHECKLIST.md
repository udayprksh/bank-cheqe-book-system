# UAT Checklist

Master v1.5 section 16, in order. Use made-up data only. Assigning serials, Pass, Cancel and dispatch cannot be undone.

**Setup:** `docker compose up -d --build --wait`, then http://localhost:5173. Logins are in
`../README.md`. "Branch A" is `branch1`, "Branch B" is `branch2`.

**Serial numbers:** the expected values below assume a database with no print jobs. Otherwise check that
each range follows the last one in Global Serial Control.

**Automated:** "Yes" means the rule is covered by an automated test. It does not replace your check.

| ID | Steps | Expected | Automated | Result |
|---|---|---|---|---|
| 01 | Branch A: Request History | Only BR001 requests | Yes | |
| 02 | As Branch B, open Branch A's edit page address `/branch/requests/<id>/edit` | Not found; Audit History shows `ACCESS DENIED` | Yes | |
| 03 | New request without the attestation tick | Cannot submit | Yes | |
| 04 | Branch A: submit SB, 25 leaves | Appears in Admin Request Review; no serials | Yes | |
| 05 | Return one request and reject another | Reason required; history updated | Yes | |
| 06 | Approve a request | `PRINT READY`; serial counters unchanged | Yes | |
| 07 | Print the first SB request (1 book, 25) | Serials 101–125; next SB 126 | Yes | |
| 08 | Print an SB request from Branch B | 126–150 | Yes | |
| 09 | Print the first CA request (25) | `CA_FAMILY` 101–125 | Yes | |
| 10 | Print a CC then an OD request (25) | CC 126–150; OD 151–175 | Yes | |
| 11 | Compare 07 and 09 | Both groups start at 101 | Yes | |
| 12 | Print a request for 2 books of 25 | Two consecutive ranges, two history rows | Yes | |
| 13 | Two Admin sessions print different SB requests for the first time together | No overlap or gap | Yes | |
| 14 | Print Again before Pass | Same numbers; print count goes up; next serial unchanged | Yes | |
| 15 | Print, reload the page, then Print Again | Output is cleared, then shown again with the same numbers | Yes | |
| 16 | Open a job that has not been printed | Pass is not available; not offered for dispatch | Yes | |
| 17 | Tick every item, Pass | `PRINT VERIFIED APPROVED`; offered for dispatch; no more printing | Yes | |
| 18 | On another job, Cancel Print with a reason | `PRINT EXCEPTION`; serials void; no more printing | Yes | |
| 19 | Create a dispatch; View Slip | Ranges match Global Serial Control history | Yes | |
| 20 | Try to change a serial on the slip | No field for it | Yes | |
| 21 | Print Slip twice | Second is `DUPLICATE COPY 2`; both in Audit History | Yes | |
| 22 | Mark dispatched; Branch B, then Branch A, Confirm Receipt | Only Branch A can see and confirm | Yes | |
| 23 | Look for any way to reset or lower a serial counter | None; see note 1 | Yes | |
| 24 | Look for an account type other than SB, CA, CC, OD | None can be chosen or sent | Yes | |
| 25 | Print output for a 25-leaf book | Branch address from Branch Master; 9 sheets; last has 2 blank positions | Yes | |
| 26 | Account number and name positions on real stationery | **Blocked:** no stationery (B2) | No | Blocked |
| 27 | Bottom-centre line in bank MICR encoding | **Blocked:** no MICR specification or codes (B3, B4) | No | Blocked |
| 28 | Change the branch address, then open an earlier job's output | Old address is kept | Yes | |
| 29 | Books of 20, 50 and 100 leaves | 7, 17 and 34 sheets | Yes | |

**Note 1:** the expected result says the backend "rejects and logs the attempt". The application has no
route for a reset, so there is nothing to call; the database refuses a backward change made directly,
and the application cannot log that. Accept this or raise a change request.

## Also check

| Check | Expected | Result |
|---|---|---|
| Branch: Report Discrepancy, then Confirm Receipt | Admin sees the discrepancy; receipt needs remarks | |
| Account numbers on screens, slips and Audit History | Masked; full only in the print output | |
| Audit History, search a received request number | Every step from submission to receipt | |
| Five wrong passwords | Account locked | |
| Screens at the bank's usual PC resolution | Usable; at about 1200px Admin tables scroll sideways | |

## Sign-off

| Role | Name | Date | Decision |
|---|---|---|---|
| Bank Product Owner | | | |
| Head Office print room | | | |
| Branch representative | | | |

## Defects

| No. | UAT ID | What happened | Severity | Status |
|---|---|---|---|---|
