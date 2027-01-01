import { expect, test } from '@playwright/test'

import { signIn } from './helpers'

test('A verified book is dispatched, its slip printed and its receipt confirmed', async ({ page }) => {
  const stamp = String(Date.now())
  const customer = `E2E Dispatch ${stamp.slice(-8)}`
  const account = `6${stamp.slice(-11)}`
  const dialog = page.getByRole('dialog')
  const logout = () => page.getByRole('button', { name: /Logout/ }).click()

  await signIn(page, 'branch1', 'Branch@123')
  await page.getByRole('link', { name: 'New Cheque Book Request' }).first().click()
  await page.getByLabel('Customer Name').fill(customer)
  await page.getByLabel('Account Number').fill(account)
  await page.getByLabel('Account Product Code').selectOption('OD')
  await page.getByLabel('Number of Leaves').selectOption('20')
  await page.getByRole('checkbox').check()
  await page.getByRole('button', { name: /Submit Request/ }).click()
  const requestNo = (await page.getByRole('status').textContent())!.match(/CBR-\d{4}-\d{6}/)![0]
  await logout()

  await signIn(page, 'admin', 'Admin@123')
  await page.getByRole('link', { name: 'Request Review' }).click()
  await page.getByRole('row').filter({ hasText: customer }).getByRole('button', { name: 'Review' }).click()
  await dialog.getByRole('checkbox').check()
  await dialog.getByRole('button', { name: 'Approve', exact: true }).click()
  await dialog.getByRole('button', { name: 'Confirm Approve' }).click()
  await expect(page.getByRole('status')).toContainText('ready for printing')
  await page.getByRole('link', { name: 'Print Queue' }).click()
  await page.getByRole('row').filter({ hasText: requestNo }).getByRole('link', { name: 'View Details' }).click()
  await page.getByRole('button', { name: 'Print Once' }).click()
  await dialog.getByRole('checkbox').check()
  await dialog.getByRole('button', { name: 'Confirm Print Once' }).click()
  await page.getByRole('button', { name: 'Show Print Output' }).click()
  await page.getByLabel('Outcome').selectOption('PRINTED')
  await page.getByLabel('Sheets Printed').fill('7')
  await page.getByLabel('Print Location / Printer').fill('Test room')
  await page.getByLabel('Stationery Batch Reference').fill('TEST-BATCH')
  await page.getByRole('button', { name: 'Record Outcome' }).click()
  await dialog.getByRole('button', { name: 'Confirm Outcome' }).click()
  await expect(page.getByRole('checkbox')).toHaveCount(13)
  for (const box of await page.getByRole('checkbox').all()) await box.check()
  await page.getByRole('button', { name: 'PASS', exact: true }).click()
  await dialog.getByRole('button', { name: 'Confirm PASS' }).click()
  await expect(page.getByRole('status')).toContainText('ready for dispatch')

  await page.getByRole('link', { name: 'Dispatch Management' }).click()
  await page.getByRole('checkbox', { name: `Select ${requestNo} book 1` }).check()
  await page.getByRole('button', { name: /Create Dispatch/ }).click()
  await expect(dialog).toBeVisible()
  const title = await dialog.getAttribute('aria-label')
  const dispatchNo = title!.match(/DSP-\d{4}-\d{6}/)![0]
  await dialog.getByLabel('Courier / Messenger Name').fill('Sample Courier')
  await dialog.getByLabel('Tracking Number').fill('TEST-TRACK')
  await dialog.getByRole('button', { name: 'Save Dispatch Details' }).click()
  const card = page.locator('.detail-item').filter({ hasText: dispatchNo })
  await card.getByRole('button', { name: 'Mark as Dispatched' }).click()
  await dialog.getByRole('button', { name: 'Confirm Dispatched' }).click()
  await expect(card).toHaveCount(0)

  await page.getByRole('link', { name: 'Dispatch Slips' }).click()
  const select = page.getByLabel('Select dispatch')
  await select.selectOption({ label: `${dispatchNo} – DISPATCHED` })
  await expect(page.getByText('Not printed yet')).toBeVisible()
  // Stand in for the print dialog, so the page can be checked as it would print.
  await page.evaluate(() => { window.print = () => {} })
  await page.getByRole('button', { name: /Print Slip/ }).click()
  await expect(page.getByText('Copy 1, printed by')).toBeVisible()
  await expect(page.getByText(/DUPLICATE COPY/)).toHaveCount(0)
  await page.getByRole('button', { name: /Print Slip/ }).click()
  await expect(page.getByText('DUPLICATE COPY 2')).toBeVisible()
  await page.emulateMedia({ media: 'print' })
  await expect(page.getByText('BANK – CHEQUE BOOK DISPATCH SLIP')).toBeVisible()
  await expect(page.getByRole('link', { name: 'Dispatch Management' })).toBeHidden()
  await expect(select).toBeHidden()
  await expect(page.getByText(account)).toHaveCount(0)
  await page.emulateMedia({ media: 'screen' })
  await logout()

  await signIn(page, 'branch1', 'Branch@123')
  await page.getByRole('link', { name: 'Confirm Receipt' }).click()
  await page.getByRole('row').filter({ hasText: dispatchNo }).getByRole('button', { name: 'Confirm Receipt' }).click()
  await dialog.getByRole('checkbox').check()
  await dialog.getByRole('button', { name: 'Confirm Receipt' }).click()
  await expect(page.getByText(/Received by Branch User/).first()).toBeVisible()
  await page.getByRole('link', { name: 'My Dispatches' }).click()
  await expect(page.getByRole('row').filter({ hasText: dispatchNo })).toContainText('RECEIVED')
  await logout()

  // Every step of this request is in the audit trail.
  await signIn(page, 'admin', 'Admin@123')
  await page.getByRole('link', { name: 'Audit History' }).click()
  await page.getByLabel('Search audit history').fill(requestNo)
  for (const action of ['REQUEST SUBMITTED', 'REQUEST APPROVED', 'SERIALS ALLOCATED', 'PRINT VERIFIED', 'DISPATCHED', 'RECEIPT CONFIRMED']) {
    await expect(page.getByRole('cell', { name: action, exact: true })).toBeVisible()
  }
})
