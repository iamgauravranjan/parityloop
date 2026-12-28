import { expect, test } from '@playwright/test'

const sample = 'backend/samples/tds'

test('real backend: upload, repair loop, attempts, parity, accept', async ({ page }) => {
  await page.goto('/')
  await page.getByLabel('COBOL file').setInputFiles(`${sample}/program.cbl`)
  await page.getByLabel('Input records file').setInputFiles(`${sample}/input.txt`)
  await page.getByRole('button', { name: 'Start' }).click()

  await expect(page).toHaveURL(/\/jobs\/j_[0-9a-f]+$/)
  await expect(page.getByTestId('status-badge')).toHaveText('Done', { timeout: 45_000 })
  await expect(page.getByText('Verified on 200 test inputs: every output matched.')).toBeVisible()
  await expect(page.getByText('2 attempts, the last one passed.')).toBeVisible()

  const results = page.getByRole('navigation', { name: 'Run results' })
  await results.getByRole('link', { name: 'Attempts' }).click()
  await expect(page.getByText('Passed on attempt 2 of 2.')).toBeVisible()
  await expect(page.getByTestId('attempt-row')).toHaveCount(2)

  await page.getByRole('navigation').first().getByRole('link', { name: 'Parity' }).click()
  await expect(page.getByText('200 of 200 records matched')).toBeVisible()
  const outputs = page.getByRole('region', { name: 'Program outputs' })
  await expect(outputs.getByTestId('output-row')).toHaveCount(50)
  await expect(outputs.getByTestId('output-row').first()).toContainText('FDA0000')

  await page.getByRole('navigation').first().getByRole('link', { name: 'Review' }).click()
  const decision = page.getByTestId('review-state')
  await expect(decision).toHaveText('No decision yet.')
  await page.getByRole('region', { name: 'Decision' }).getByRole('button', { name: 'Accept' }).click()
  await expect(decision).toHaveText('Accepted.')
})

test('real backend: records of different widths are refused', async ({ page }) => {
  await page.goto('/')
  await page.getByLabel('COBOL file').setInputFiles(`${sample}/program.cbl`)
  await page.getByLabel('Input records file').setInputFiles({
    name: 'bad.txt',
    mimeType: 'text/plain',
    buffer: Buffer.from('ACCT00100010000005000\nACCT002000025\n'),
  })
  await page.getByRole('button', { name: 'Start' }).click()
  await expect(page.getByRole('alert')).toContainText('wrong width starting at line 2')
  await expect(page.getByRole('alert')).toContainText('INVALID_INPUT')
  await expect(page).toHaveURL(/\/$/)
})
