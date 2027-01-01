import { expect, test, type Page } from '@playwright/test'

import { signIn } from './helpers'

async function submitAsBranch(page: Page, customer: string, account: string) {
  await signIn(page, 'branch1', 'Branch@123')
  await page.getByRole('link', { name: 'New Cheque Book Request' }).first().click()
  await page.getByLabel('Customer Name').fill(customer)
  await page.getByLabel('Account Number').fill(account)
  await page.getByLabel('Account Product Code').selectOption('SB')
  await page.getByLabel('Number of Leaves').selectOption('25')
  await page.getByRole('checkbox').check()
  await page.getByRole('button', { name: /Submit Request/ }).click()
  await expect(page.getByRole('status')).toContainText('submitted successfully')
  await page.getByRole('button', { name: /Logout/ }).click()
}

test('Head Office returns a request, the branch corrects it, Head Office approves it', async ({ page }) => {
  const stamp = String(Date.now())
  const customer = `E2E Review ${stamp.slice(-8)}`
  const row = () => page.getByRole('row').filter({ hasText: customer })
  const dialog = page.getByRole('dialog')

  await submitAsBranch(page, customer, stamp.slice(-12))

  await signIn(page, 'admin', 'Admin@123')
  await page.getByRole('link', { name: 'Request Review' }).click()
  await row().getByRole('button', { name: 'Review' }).click()
  await dialog.getByLabel('Reason').fill('Please correct the name')
  await dialog.getByRole('button', { name: 'Return', exact: true }).click()
  await dialog.getByRole('button', { name: 'Confirm Return' }).click()
  await expect(page.getByRole('status')).toContainText('returned to the branch')
  await page.getByRole('button', { name: /Logout/ }).click()

  await signIn(page, 'branch1', 'Branch@123')
  await page.getByRole('link', { name: 'Request History' }).click()
  await row().getByRole('button', { name: 'View Details' }).click()
  await expect(dialog).toContainText('Reason: Please correct the name')
  await dialog.getByRole('link', { name: 'Correct and resubmit' }).click()
  await page.getByLabel('Remarks').fill('Name checked')
  await page.getByRole('checkbox').check()
  await page.getByRole('button', { name: /Resubmit Request/ }).click()
  await expect(row()).toContainText('RESUBMITTED')
  await page.getByRole('button', { name: /Logout/ }).click()

  await signIn(page, 'admin', 'Admin@123')
  await page.getByRole('link', { name: 'Request Review' }).click()
  await row().getByRole('button', { name: 'Review' }).click()
  await dialog.getByRole('checkbox').check()
  await dialog.getByRole('button', { name: 'Approve', exact: true }).click()
  await dialog.getByRole('button', { name: 'Confirm Approve' }).click()
  await expect(page.getByRole('status')).toContainText('ready for printing')
  await expect(row()).toHaveCount(0)

  await page.getByRole('link', { name: 'All Branch Requests' }).click()
  await page.getByLabel('Status').selectOption('PRINT_READY')
  await expect(row()).toContainText('PRINT READY')
})
