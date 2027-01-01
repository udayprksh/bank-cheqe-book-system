# What we need from the bank to print real cheque books

The system currently prints test output only. Please provide the items below. Use specimen or
dummy data only, not real customer details.

## 1. Cheque stationery

| # | What we need | Why |
|---|---|---|
| 1.1 | Blank, unused sheets of the actual stationery, as physical paper and not a scan (enough for repeated test prints) | To measure positions and test print |
| 1.2 | Exact sheet size in millimetres and orientation | To set up the page |
| 1.3 | The printer's drawing or specification of the sheet, if one exists | Field positions |
| 1.4 | One correctly printed specimen cheque sheet | Shows where each detail should go |
| 1.5 | Name and reference of the stationery supplier and stationery version | To record which paper the layout was approved for |

## 2. MICR line (bottom of the cheque)

| # | What we need |
|---|---|
| 2.1 | The written MICR line specification: order of the fields, number of digits in each, separators and position |
| 2.2 | The MICR font and encoding to be used |
| 2.3 | Whether magnetic ink or MICR toner is required, and which |
| 2.4 | How cheque numbers are written (for example, with leading zeros) |

## 3. Printer and print room

| # | What we need |
|---|---|
| 3.1 | Make and model of the printer that will print the cheques, and its MICR capability |
| 3.2 | Paper tray, feed direction and print settings used for this stationery |
| 3.3 | The computer and web browser used at Head Office for printing |
| 3.4 | Access to that printer for alignment tests |

## 4. Codes and branch data

| # | What we need |
|---|---|
| 4.1 | Account code and transaction code for each account type: SB, CA, CC, OD, with the date they apply from |
| 4.2 | For every branch: branch code, name, full address as it should be printed, and MICR code |
| 4.3 | Longest account number, and how long and joint-account names should be printed |

## 5. Cheque numbers

| # | What we need |
|---|---|
| 5.1 | The last cheque number already used for Savings Bank (SB) |
| 5.2 | The last cheque number already used for CA, CC and OD (they share one series) |
| 5.3 | Approval of the leaf counts: 20, 25, 50 and 100 |

## 6. Written decisions

| # | Please confirm in writing |
|---|---|
| 6.1 | A cheque book may be printed again with the same numbers until it is passed. (The approved requirement document says no reprint, so this change needs written approval.) |
| 6.2 | When a print is cancelled, its numbers are blocked and never reused |
| 6.3 | The procedure for spoiled sheets: holding, destroying and recording them |
| 6.4 | Who may print and who may verify, and whether they must be different people |

## 7. Approval

| # | What we need |
|---|---|
| 7.1 | A named person to check and sign off test prints, including a MICR reading test |
| 7.2 | Bank Operations' written approval before real cheques are printed |

## What happens after we receive these

1. Measure the stationery and set the print positions.
2. Add the account codes, transaction codes, branch details and starting numbers.
3. Build MICR printing to the bank's specification. Ordinary fonts and ink are not enough.
4. Test print on the bank's printer and stationery, and check MICR readability.
5. Obtain sign-off, then switch on real printing.

This list covers cheque printing only. Going live also needs hosting, security review, backups and
user acceptance testing (see `PRODUCTION_READINESS.md`).
