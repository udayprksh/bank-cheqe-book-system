import { expect, test } from '@playwright/test'

import { signIn } from './helpers'

test('a branch submits a request that no other branch can see', async ({ page }) => {
  const customer = `E2E Customer ${String(Date.now()).slice(-8)}`
  await signIn(page, 'branch1', 'Branch@123')

  await page.getByRole('link', { name: 'New Cheque Book Request' }).first().click()
  await page.getByLabel('Customer Name').fill(customer)
  await page.getByLabel('Account Number').fill('1112345678901')
  await page.getByLabel('Account Product Code').selectOption('SB')
  await page.getByLabel('Number of Leaves').selectOption('25')
  await page.getByRole('checkbox').check()
  await page.getByRole('button', { name: /Submit Request/ }).click()

  await expect(page.getByRole('status')).toContainText('submitted successfully')
  const row = page.getByRole('row').filter({ hasText: customer })
  await expect(row).toContainText('••••••8901')
  await expect(row).toContainText('SUBMITTED')
  await row.getByRole('button', { name: 'View Details' }).click()
  await expect(page.getByRole('dialog')).toContainText('Status Timeline')
  await expect(page.getByRole('dialog')).not.toContainText('1112345678901')

  const list: { id: number; customer_name: string }[] = await (
    await page.request.get('/api/v1/branch/requests')
  ).json()
  const id = list.find((r) => r.customer_name === customer)!.id

  await page.getByRole('button', { name: 'Close' }).last().click()
  await page.getByRole('button', { name: /Logout/ }).click()
  await signIn(page, 'branch2', 'Branch@123')
  await page.getByRole('link', { name: 'Request History' }).click()

  await expect(page.getByRole('heading', { name: 'Request History' })).toBeVisible()
  await expect(page.getByText(customer)).toHaveCount(0)
  expect((await page.request.get(`/api/v1/branch/requests/${id}`)).status()).toBe(404)
})
