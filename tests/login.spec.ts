import { expect, test } from '@playwright/test'
import type { Page } from '@playwright/test'

test.use({ storageState: { cookies: [], origins: [] } })

async function signIn(page: Page, name: string, role: 'Developer' | 'Admin') {
  await page.getByLabel('Your name').fill(name)
  await page.getByText(role, { exact: true }).click()
  await page.getByRole('button', { name: `Continue as ${role}` }).click()
}

test('a developer sees only their own runs, an admin sees everyone’s', async ({ page }) => {
  await page.goto('/')
  await expect(page).toHaveURL(/\/login$/)
  await expect(page.getByRole('button', { name: 'Continue as Developer' })).toBeDisabled()
  await signIn(page, 'Asha', 'Developer')
  await expect(page.getByRole('heading', { name: 'Upload a COBOL module' })).toBeVisible()
  await page.getByRole('link', { name: 'My runs' }).click()
  await expect(page.getByRole('table', { name: 'My runs' }).locator('tbody tr')).toHaveCount(2)
  await expect(page.getByText('Gemini cost')).toHaveCount(0)
  await expect(page.getByRole('link', { name: 'Activity' })).toHaveCount(0)
  await page.goto('/activity')
  await expect(page).toHaveURL(/\/runs$/)
  await page.getByLabel('Result').selectOption('Mismatches')
  await expect(page.getByRole('table', { name: 'My runs' }).locator('tbody tr')).toHaveCount(1)

  await page.getByRole('button', { name: 'Sign out' }).click()
  await expect(page).toHaveURL(/\/login$/)
  await signIn(page, 'Meera', 'Admin')
  await page.goto('/runs')
  await expect(page.getByRole('heading', { name: 'All runs' })).toBeVisible()
  const rows = page.getByRole('table', { name: 'All runs' }).locator('tbody tr')
  await expect(rows).toHaveCount(5)
  await page.getByLabel('Started by').selectOption('Ravi')
  await expect(rows).toHaveCount(1)

  await page.getByRole('link', { name: 'Activity' }).click()
  await expect(page.getByRole('table', { name: 'People' })).toContainText('Ravi')
  await expect(page.getByRole('table', { name: 'Activity' }).locator('tbody tr').first()).toContainText('Meera')
})

test('signing in returns to the page that was asked for, and the decision carries the name', async ({ page }) => {
  await page.goto('/jobs/j_repair_failed/review')
  await signIn(page, 'Meera', 'Admin')
  await expect(page).toHaveURL(/\/jobs\/j_repair_failed\/review$/)
  await page.getByRole('button', { name: 'Accept', exact: true }).click()
  await expect(page.getByRole('region', { name: 'Decision' })).toContainText('by Meera')

  // The next person starts fresh, not on the last person's run.
  await page.getByRole('button', { name: 'Sign out' }).click()
  await signIn(page, 'Ravi', 'Developer')
  await expect(page.getByRole('heading', { name: 'Upload a COBOL module' })).toBeVisible()
})
