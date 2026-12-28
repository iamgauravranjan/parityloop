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
  await expect(firstRule).toHaveClass(/bg-orange-50/)

  await page.getByRole('button', { name: 'Edit Python' }).click()
  await page.getByRole('button', { name: 'Cancel' }).click()
  await expect(page.getByRole('button', { name: 'Edit Python' })).toBeVisible()

  await page.getByRole('link', { name: 'Parity' }).click()
  await expect(page.getByText('497 of 500 records matched')).toBeVisible()
  await expect(page.getByRole('region', { name: 'Mismatches' }).locator('tbody tr')).toHaveCount(3)

  const outputs = page.getByRole('region', { name: 'Program outputs' })
  await expect(outputs.getByTestId('output-row')).toHaveCount(50)
  await expect(outputs.getByText('Page 1 of 10')).toBeVisible()
  await outputs.getByRole('button', { name: 'Next' }).click()
  await expect(outputs.getByTestId('output-row').first()).toContainText('#51')
  await outputs.getByLabel('Show only mismatches').check()
  await expect(outputs.getByTestId('output-row')).toHaveCount(3)
  await expect(outputs.getByTestId('output-row').first().locator('mark')).toHaveCount(2)
  await outputs.getByLabel('Search outputs').fill('10.26')
  await expect(outputs.getByTestId('output-row')).toHaveCount(1)
  await outputs.getByLabel('Search outputs').fill('no such value')
  await expect(outputs.getByText('No records match this filter.')).toBeVisible()

  await page.getByRole('link', { name: 'Compare' }).click()
  await expect(page.getByRole('row', { name: /One-shot Gemini baseline/ })).toBeVisible()
  await expect(page.getByRole('row', { name: /ParityLoop/ })).toBeVisible()
  await expect(page.getByRole('row', { name: /ParityLoop/ })).toContainText('100.0%')
})

test('the Code page shows COBOL, Python and Java with their outputs', async ({ page }) => {
  await page.goto('/jobs/j_repair_failed/code')
  await expect(page.getByLabel('COBOL code')).toContainText('IDENTIFICATION')
  await expect(page.getByLabel('Python code')).toContainText('def')
  await expect(page.getByLabel('Java code')).toContainText('public class Ported')
  const outputs = page.getByLabel('Program outputs')
  for (const id of ['cobol-output', 'python-output', 'java-output']) {
    await expect(outputs.getByTestId(id).first()).toBeVisible()
  }
  await expect(outputs.getByText('Python matches 497 of 500')).toBeVisible()
  await expect(outputs.getByText('Java matches 500 of 500')).toBeVisible()
})

test('the Logic page shows rules, branches and boundary tests', async ({ page }) => {
  await page.goto('/jobs/j_repair_failed/logic')
  await expect(page.getByText('3 of 4')).toBeVisible()
  await expect(page.getByTestId('logic-rule-r1')).toContainText('differs on 4 of 502 records')
  await page.getByTestId('logic-rule-r3').click()
  await expect(page.getByTestId('logic-rule-r3')).toHaveAttribute('aria-pressed', 'true')
  await expect(page.getByTestId('branch-row').filter({ hasText: 'not reached' })).toHaveCount(1)
  await expect(page.getByTestId('boundary-row').filter({ hasText: 'no input found' })).toHaveCount(1)
  await expect(page.getByLabel('Generated tests')).toContainText('Python matches 1 of 2')
})

test('the trap scanner shows each trap, its evidence and the result', async ({ page }) => {
  await page.goto('/jobs/j_repair_failed/traps')
  const cards = page.getByTestId('trap-card')
  await expect(cards).toHaveCount(3)
  await expect(cards.first()).toContainText('final Python fails on 2 of 62')
  await expect(cards.first()).toContainText('The first Python got 40 of them wrong.')
  await expect(cards.first().getByTestId('trap-example')).toContainText('interest=10.24')
  await expect(cards.nth(2)).toContainText('No test record ran this line.')
  await cards.nth(2).getByRole('button', { name: 'Show line 5' }).click()
  await expect(cards.nth(2).getByRole('button')).toHaveAttribute('aria-pressed', 'true')
})
