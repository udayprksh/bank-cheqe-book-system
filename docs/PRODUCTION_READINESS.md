# Production Readiness Checklist and Known Issues

**Status on 2027-01-01: not ready for production.**

## Blocks physical cheque printing

| Gate | Needs | Ref |
|---|---|---|
| [ ] Print-failure rule confirmed | Bank | D2 |
| [ ] Serial format and opening values approved | Bank | B1 |
| [ ] Stationery validated, coordinates calibrated | Bank | B2 |
| [ ] Approved MICR encoding, ink and equipment implemented | Bank, then development | B3 |
| [ ] Account and transaction codes configured (no tool loads them yet) | Bank, then development | B4 |
| [ ] Printer and print-room process validated | Bank | B5 |
| [ ] Failed-sheet quarantine and destruction procedure | Bank | B6 |
| [ ] Bank Operations approval, then the code change that enables production output | Bank, then development | |

## Blocks any go-live

| Gate | Needs |
|---|---|
| [ ] UAT completed and signed (`UAT_CHECKLIST.md`) | Bank |
| [ ] Point-in-time database recovery (WAL archiving), so a restore cannot lose issued serials. Only daily dumps are provided | Bank IT |
| [ ] RPO and RTO agreed; restore rehearsed on the hosting platform | Bank IT |
| [ ] Hosting, network restriction and TLS certificate | Bank IT |
| [ ] Password, MFA and session standards. There is no MFA and no password change or reset | Bank, then development |
| [ ] Custody of the database administrator and owner passwords; all three are in one `.env` file. The administrator is still a superuser and either account could disable the protections | Bank IT |
| [ ] Encryption key custody and rotation. Rotation is not built | Bank, then development |
| [ ] Retention rules for audit records, backups and logs | Bank |
| [ ] Independent security review and penetration test | Bank |
| [ ] Monitoring and alerting | Bank IT |
| [ ] Quick guides, print-room procedure and training (SOW deliverables, not written) | Delivery team and bank |
| [ ] Decision on the public repository | Owner (O1) |
| [ ] SOW change note for the removed Reports module | Owner (D11) |

## Done

- [x] Production Docker configuration: HTTPS, security headers, no published database, Secure cookies
- [x] Demo logins and API documentation off in production
- [x] Branch and user loading from the command line
- [x] Restricted database account for the application, with database protections for records
- [x] Backup and restore scripts, tried on a local test stack
- [x] Automated tests, and a setup from a fresh clone on the development machine

## Known issues

| Issue | Effect |
|---|---|
| A prepared dispatch cannot be cancelled (P32) | A wrong selection stays in that dispatch |
| Nothing marks a request `COMPLETED` (P36) | Requests end at `RECEIVED` |
| Admin tables need sideways scrolling at about 1200px | Request number still opens the request |
| Admin lists have no paging (P19) | Will slow down with many requests |
| Script bundle just over 500 kB | Slower first load on a slow branch link |
| Browser print menu and screenshots cannot be blocked (P29) | Print-room procedure must cover it |
| The HTTP redirect goes to port 443 | A different `HTTPS_PORT` needs users to type the full address |
| Phone and tablet widths, large volumes: not tested | Unknown |
| No CI pipeline | Tests are run by hand |
