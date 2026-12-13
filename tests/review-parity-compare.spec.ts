import { expect, test } from '@playwright/test'

test('review, parity, and comparison screens work', async ({ page }) => {
  await page.goto('/jobs/j_repair_failed/review')
  await expect(page.getByText('Needs review', { exact: true }).first()).toBeVisible()
  await expect(page.getByRole('heading', { name: 'COBOL' })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Python' })).toBeVisible()
  const editors = page.locator('.monaco-editor')
  await expect(editors).toHaveCount(2)
  await expect(editors.nth(0)).toBeVisible()
  await expect(editors.nth(1)).toBeVisible()

  const firstRule = page.getByTestId('rule-r2')
  await firstRule.click()
  await expect(firstRule).toHaveAttribute('aria-pressed', 'true')
  await expect(firstRule).toHaveClass(/bg-blue-50/)

  await page.getByRole('button', { name: 'Edit Python' }).click()
  await page.getByRole('button', { name: 'Cancel' }).click()
  await expect(page.getByRole('button', { name: 'Edit Python' })).toBeVisible()

  await page.getByRole('link', { name: 'Parity' }).click()
  await expect(page.getByText('497 of 500 records matched')).toBeVisible()
  await expect(page.locator('tbody tr')).toHaveCount(3)

  await page.getByRole('link', { name: 'Compare' }).click()
  await expect(page.getByRole('row', { name: /One-shot Gemini baseline/ })).toBeVisible()
  await expect(page.getByRole('row', { name: /ParityLoop/ })).toBeVisible()
  await expect(page.getByRole('row', { name: /ParityLoop/ })).toContainText('100.0%')
})
