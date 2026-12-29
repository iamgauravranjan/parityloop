import { expect, test } from '@playwright/test'

test('test cases: all three programs pass, and a wrong own answer fails', async ({ page }) => {
  await page.goto('/jobs/j_repair_success')
  await page.getByRole('link', { name: 'Test cases' }).click()
  await expect(page.getByTestId('test-case')).toHaveCount(2)
  await page.getByRole('button', { name: 'Run all 2 test cases' }).click()
  await expect(page.getByRole('heading', { name: /^Passed: COBOL, Python, Java/ })).toBeVisible()
  await expect(page.getByTestId('score-java')).toContainText('2 / 2')

  await page.getByRole('button', { name: 'Start from record 1' }).click()
  await expect(page.getByRole('button', { name: 'Run all 3 test cases' })).toBeDisabled()
  await page.getByLabel('Expected interest').fill('9.99')
  await page.getByRole('button', { name: 'Run all 3 test cases' }).click()
  await expect(page.getByRole('heading', { name: 'Some test cases failed' })).toBeVisible()
  await expect(page.getByTestId('test-case').last()).toContainText('failed')
})

test('test cases: wrong Python fails while COBOL and Java pass', async ({ page }) => {
  await page.goto('/jobs/j_repair_failed/tests')
  await page.getByRole('button', { name: 'Run all 2 test cases' }).click()
  await expect(page.getByTestId('score-python')).toContainText('1 / 2')
  await expect(page.getByTestId('score-cobol')).toContainText('2 / 2')
})
