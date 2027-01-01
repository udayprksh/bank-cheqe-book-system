import type { Page } from '@playwright/test'

// Demo logins created by `python -m app.cli seed-demo` (backend/app/seed.py).
export async function signIn(page: Page, username: string, password: string) {
  await page.goto('/login')
  await page.getByLabel('Username').fill(username)
  await page.getByLabel('Password').fill(password)
  await page.getByRole('button', { name: /Sign in/ }).click()
}
