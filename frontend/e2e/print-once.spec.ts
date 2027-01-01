import { expect, test } from '@playwright/test'

import { signIn } from './helpers'

test('Print Once, record the outcome and verify, with no way to print again', async ({ page }) => {
  const stamp = String(Date.now())
  const customer = `E2E Once ${stamp.slice(-8)}`
  const account = `8${stamp.slice(-11)}`
  const dialog = page.getByRole('dialog')

  await signIn(page, 'branch1', 'Branch@123')
  await page.getByRole('link', { name: 'New Cheque Book Request' }).first().click()
  await page.getByLabel('Customer Name').fill(customer)
  await page.getByLabel('Account Number').fill(account)
  await page.getByLabel('Account Product Code').selectOption('CC')
  await page.getByLabel('Number of Leaves').selectOption('20')
  await page.getByRole('checkbox').check()
  await page.getByRole('button', { name: /Submit Request/ }).click()
  const submitted = await page.getByRole('status').textContent()
  const requestNo = submitted!.match(/CBR-\d{4}-\d{6}/)![0]
  await page.getByRole('button', { name: /Logout/ }).click()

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
  await expect(page.getByText('PRINT LOCKED')).toBeVisible()

  await page.getByRole('button', { name: 'Show Print Output' }).click()
  await expect(page.getByText(`A/c: ${account}`).first()).toBeVisible()
  // A browser print shows only the output sheets, marked as a test.
  await page.emulateMedia({ media: 'print' })
  await expect(page.getByText('TEST ONLY').first()).toBeVisible()
  await expect(page.getByRole('link', { name: 'Print Queue' })).toBeHidden()
  await expect(page.getByText('PRINT LOCKED')).toBeHidden()
  await expect(page.getByText(`A/c: ${account}`).first()).toBeVisible()
  // 20 leaves: seven sheets, one per page, and no blank pages around them.
  const pdf = await page.pdf()
  expect(pdf.toString('latin1').match(/\/Type\s*\/Page\b/g)).toHaveLength(7)
  await page.emulateMedia({ media: 'screen' })
  // Reloading loses the output for good.
  page.on('dialog', (leave) => leave.accept())
  await page.reload()
  await expect(page.getByText(/cannot be shown again/)).toBeVisible()
  await expect(page.getByText(account)).toHaveCount(0)

  await page.getByLabel('Outcome').selectOption('PRINTED')
  await page.getByLabel('Sheets Printed').fill('7')
  await page.getByLabel('Print Location / Printer').fill('Test room')
  await page.getByLabel('Stationery Batch Reference').fill('TEST-BATCH')
  await page.getByRole('button', { name: 'Record Outcome' }).click()
  await dialog.getByRole('button', { name: 'Confirm Outcome' }).click()

  await expect(page.getByText('Physical Verification')).toBeVisible()
  await expect(page.getByRole('checkbox')).toHaveCount(13)
  for (const box of await page.getByRole('checkbox').all()) await box.check()
  await page.getByRole('button', { name: 'PASS', exact: true }).click()
  await dialog.getByRole('button', { name: 'Confirm PASS' }).click()
  await expect(page.getByRole('status')).toContainText('ready for dispatch')
  await expect(page.getByRole('button', { name: /Print/ })).toHaveCount(0)
})
