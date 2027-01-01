import { expect, test } from '@playwright/test'

import { signIn } from './helpers'

test('an approved request reaches the print queue with a sample preview', async ({ page }) => {
  const stamp = String(Date.now())
  const customer = `E2E Print ${stamp.slice(-8)}`
  const dialog = page.getByRole('dialog')

  await signIn(page, 'branch1', 'Branch@123')
  await page.getByRole('link', { name: 'New Cheque Book Request' }).first().click()
  await page.getByLabel('Customer Name').fill(customer)
  await page.getByLabel('Account Number').fill(`9${stamp.slice(-11)}`)
  await page.getByLabel('Account Product Code').selectOption('SB')
  await page.getByLabel('Number of Leaves').selectOption('25')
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
  await expect(page.getByText('Production printing is disabled.')).toBeVisible()
  await expect(page.getByText('Sheet 1 of 9')).toBeVisible()
  await expect(page.getByRole('group', { name: 'TOP leaf' })).toContainText('SAMPLE-0001')
  await expect(page.getByRole('group', { name: 'TOP leaf' })).toContainText(customer)

  await page.emulateMedia({ media: 'print' })
  await expect(page.getByRole('group', { name: 'TOP leaf' })).toBeHidden()
})
