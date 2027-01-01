import { expect, test } from '@playwright/test'

import { signIn } from './helpers'

test('branch user signs in, cannot reach admin screens and logs out', async ({ page }) => {
  await signIn(page, 'branch1', 'Branch@123')
  await expect(page.getByRole('heading', { name: 'Branch Dashboard' })).toBeVisible()

  await page.goto('/admin/review')
  await expect(page).toHaveURL(/\/branch\/dashboard$/)
  expect((await page.request.get('/api/v1/auth/me')).ok()).toBe(true)

  await page.getByRole('button', { name: /Logout/ }).click()
  await expect(page).toHaveURL(/\/login$/)
  expect((await page.request.get('/api/v1/auth/me')).status()).toBe(401)
})

test('admin reaches the head office dashboard', async ({ page }) => {
  await signIn(page, 'admin', 'Admin@123')

  await expect(page.getByRole('heading', { name: 'Head Office Dashboard' })).toBeVisible()
})

test('a wrong password is refused', async ({ page }) => {
  await signIn(page, 'no-such-user', 'wrong-password')

  await expect(page.getByRole('alert')).toContainText('Invalid username or password')
})
