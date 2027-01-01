import { expect, test } from '@playwright/test'

import { signIn } from './helpers'

test('Head Office sees two global sequences and can pause and resume one', async ({ page }) => {
  await signIn(page, 'admin', 'Admin@123')
  await page.getByRole('link', { name: 'Global Serial Control' }).click()

  const sb = page.getByRole('region', { name: 'SB sequence' })
  const dialog = page.getByRole('dialog')
  await expect(page.getByRole('region', { name: / sequence$/ })).toHaveCount(2)
  await expect(sb).toContainText('101')

  for (const [action, status] of [['Pause', 'PAUSED'], ['Resume', 'ACTIVE']]) {
    await sb.getByRole('button', { name: `${action} Sequence` }).click()
    await dialog.getByLabel('Reason').fill('End to end check')
    await dialog.getByRole('button', { name: `${action} Sequence` }).click()
    await expect(sb).toContainText(status)
  }
  await expect(page.getByText('No serials have been allocated yet.')).toBeVisible()
})
