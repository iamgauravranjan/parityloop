import { expect, test } from '@playwright/test'

// Synthetic COBOL and input records; the mock picks the job from the file name.
const cobol = Buffer.from(
  [
    '       IDENTIFICATION DIVISION.',
    '       PROGRAM-ID. INTCALC.',
    '       PROCEDURE DIVISION.',
    '           STOP RUN.',
  ].join('\n'),
)
const inputs = Buffer.from('ACCT001,1000.00,0.0500\nACCT002,250.75,0.0325\n')

test('upload, watch the run finish, then accept on the review page', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'Upload a COBOL module' })).toBeVisible()

  const start = page.getByRole('button', { name: 'Start' })
  await expect(start).toBeDisabled()

  await page.getByLabel('COBOL file').setInputFiles({
    name: 'interest.cbl',
    mimeType: 'text/plain',
    buffer: cobol,
  })
  await page.getByLabel('Input records file').setInputFiles({
    name: 'inputs.csv',
    mimeType: 'text/csv',
    buffer: inputs,
  })
  await start.click()

  // Run page: the job polls through queued and running to done.
  await expect(page).toHaveURL(/\/jobs\/j_success$/)
  await expect(page.getByRole('heading', { name: 'Run j_success' })).toBeVisible()
  const badge = page.getByTestId('status-badge')
  await expect(badge).toHaveText(/Queued|Running/)
  await expect(badge).toHaveText('Done', { timeout: 10_000 })
  await expect(page.getByText('Verified on 500 test inputs: every output matched.')).toBeVisible()

  // Review page: decide on the port.
  await page.getByRole('navigation', { name: 'Run results' }).getByRole('link', { name: 'Review' }).click()
  await expect(page).toHaveURL(/\/jobs\/j_success\/review$/)
  await expect(page.getByRole('heading', { name: 'Python' })).toBeVisible()

  const decision = page.getByTestId('review-state')
  await expect(decision).toHaveText('No decision yet.')
  await page.getByRole('region', { name: 'Decision' }).getByRole('button', { name: 'Accept' }).click()
  await expect(decision).toHaveText('Accepted.')
})
