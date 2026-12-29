import { expect, test } from '@playwright/test'

test('verify new code: a mismatch is shown as a failure', async ({ page }) => {
  await page.goto('/')
  await page.getByRole('link', { name: 'Verify new code' }).click()
  await expect(page.getByRole('heading', { name: 'Verify new code' })).toBeVisible()
  await expect(page.getByLabel('Which run do you want to verify?').or(page.getByText('No finished runs yet'))).toBeVisible()

  await page.goto('/jobs/j_repair_failed/verify')
  await page.getByRole('button', { name: 'Verify Python' }).click()
  const result = page.getByRole('region', { name: 'Verification result' })
  await expect(result.getByRole('heading', { name: /^Python did not match COBOL on/ })).toBeVisible()
  await expect(result.getByTestId('verify-step')).toHaveCount(3)
})

test('verify new code: an own record needs the right width', async ({ page }) => {
  await page.goto('/jobs/j_repair_success/verify')
  const own = page.getByLabel('Add your own test record (optional)')
  await own.fill('123')
  await expect(page.getByRole('button', { name: 'Verify Python' })).toBeDisabled()
  await page.getByRole('button', { name: 'Start from record 1' }).click()
  await page.getByRole('button', { name: 'Verify Python' }).click()
  await expect(page.getByRole('heading', { name: /^Python verified on \d+ test inputs just now$/ })).toBeVisible()
  await expect(page.getByTestId('verify-row').last()).toContainText('Your record')
})
