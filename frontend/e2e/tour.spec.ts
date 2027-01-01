import { expect, test } from '@playwright/test'

import { signIn } from './helpers'

test('a branch user takes the tour by keyboard, and it stays off paper', async ({ page }) => {
  const writes: string[] = []
  await signIn(page, 'branch1', 'Branch@123')
  await expect(page.getByRole('heading', { name: 'Branch Dashboard' })).toBeVisible()
  page.on('request', (r) => r.method() !== 'GET' && writes.push(r.url()))

  await page.getByRole('button', { name: 'Start tour' }).click()
  const tour = page.getByRole('dialog')
  await expect(tour).toContainText('Step 1 of 7')
  await page.emulateMedia({ media: 'print' })
  await expect(tour).toBeHidden()
  await page.emulateMedia({ media: 'screen' })

  // The page behind is inert, so Tab cannot reach it.
  for (let i = 0; i < 6; i++) {
    await page.keyboard.press('Tab')
    expect(await page.evaluate(() => !document.activeElement?.closest('.app'))).toBe(true)
  }
  await tour.getByRole('button', { name: 'Next' }).focus()
  for (let step = 2; step <= 7; step++) {
    await page.keyboard.press('Enter')
    await expect(tour).toContainText(`Step ${step} of 7`)
    await expect(tour).toBeInViewport({ ratio: 1 })
  }
  await page.keyboard.press('Enter')
  await expect(tour).toHaveCount(0)
  expect(writes).toEqual([])

  await page.reload()
  await expect(page.getByRole('heading', { name: 'Branch Dashboard' })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Start tour' })).toHaveCount(0)
})

test('Head Office takes its tour, every step fitting in the window', async ({ page }) => {
  const writes: string[] = []
  await signIn(page, 'admin', 'Admin@123')
  await expect(page.getByRole('heading', { name: 'Head Office Dashboard' })).toBeVisible()
  page.on('request', (r) => r.method() !== 'GET' && writes.push(r.url()))

  await page.getByRole('button', { name: 'Start tour' }).click()
  const tour = page.getByRole('dialog')
  for (let step = 1; step <= 10; step++) {
    await expect(tour).toContainText(`Step ${step} of 10`)
    await expect(tour).toBeInViewport({ ratio: 1 })
    await page.keyboard.press('Enter')
  }
  await expect(tour).toHaveCount(0)
  await expect(page).toHaveURL(/\/admin\/dashboard$/)
  expect(writes).toEqual([])
})
