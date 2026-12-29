import { readFile } from 'node:fs/promises'
import { expect, test } from '@playwright/test'

const sample = 'backend/samples/tds'

test('real backend: upload, repair loop, attempts, parity, accept', async ({ page }) => {
  await page.goto('/')
  await page.getByLabel('COBOL file').setInputFiles(`${sample}/program.cbl`)
  await page.getByLabel('Input records file').setInputFiles(`${sample}/input.txt`)
  await page.getByRole('button', { name: 'Start' }).click()

  await expect(page).toHaveURL(/\/jobs\/j_[0-9a-f]+$/)
  await expect(page.getByTestId('status-badge')).toHaveText('Done', { timeout: 110_000 })
  await expect(page.getByText('Verified on 200 test inputs: every output matched.')).toBeVisible()
  await expect(page.getByText('2 attempts, the last one passed.')).toBeVisible()

  await expect(page.getByRole('region', { name: 'Money impact' })).toContainText(/₹[\d,]+\.\d\d/)
  const report = page.getByRole('region', { name: 'Verification report' })
  const [html] = await Promise.all([page.waitForEvent('download'), report.getByRole('button', { name: 'Printable report' }).click()])
  expect(html.suggestedFilename()).toMatch(/^parityloop-j_\w+\.html$/)
  expect(await readFile(await html.path(), 'utf8')).toContain('Verified on 200 test inputs; not a proof of equivalence.')

  const results = page.getByRole('navigation', { name: 'Run results' })
  await results.getByRole('link', { name: 'Attempts' }).click()
  await expect(page.getByText('Passed on attempt 2 of 2.')).toBeVisible()
  await expect(page.getByTestId('attempt-row')).toHaveCount(2)

  await page.getByRole('navigation').first().getByRole('link', { name: 'Parity' }).click()
  await expect(page.getByText('200 of 200 records matched')).toBeVisible()
  const outputs = page.getByRole('region', { name: 'Program outputs' })
  await expect(outputs.getByTestId('output-row')).toHaveCount(50)
  await expect(outputs.getByTestId('output-row').first()).toContainText('FDA0000')

  await page.getByRole('navigation').first().getByRole('link', { name: 'Code', exact: true }).click()
  await expect(page.getByLabel('Java code').getByText('200 of 200 test inputs matched')).toBeVisible({ timeout: 110_000 })
  await expect(page.getByLabel('Java code')).toContainText('CobolDecimal')
  await expect(outputs.getByText('Java matches 200 of 200')).toBeVisible()
  await expect(outputs.getByTestId('java-output').first()).toBeVisible()

  // Both ports are started again for real, with a record nobody has run before.
  await page.getByRole('navigation').first().getByRole('link', { name: 'Verify new code' }).click()
  const record = (await readFile(`${sample}/input.txt`, 'utf8')).split(/\r?\n/)[4]
  await page.getByLabel('Add your own test record (optional)').fill(record)
  for (const [name, steps] of [['Python', 3], ['Java', 4]] as const) {
    await page.getByRole('button', { name: `Verify ${name}` }).click()
    await expect(page.getByRole('heading', { name: `${name} verified on 201 test inputs just now` })).toBeVisible({ timeout: 60_000 })
    await expect(page.getByTestId('verify-step')).toHaveCount(steps)
    await expect(page.getByTestId('verify-step').last()).toContainText(`Run the ${name}`)
  }

  // Answers worked out from the rules: all three programs must give them.
  await page.getByRole('navigation').first().getByRole('link', { name: 'Test cases' }).click()
  await page.getByRole('button', { name: /^Run all \d+ test cases$/ }).click()
  await expect(page.getByRole('heading', { name: /^Passed: COBOL, Python, Java gave the right answer/ })).toBeVisible({ timeout: 60_000 })

  await page.getByRole('navigation').first().getByRole('link', { name: 'Traps' }).click()
  const trap = page.getByTestId('trap-card').first()
  await expect(trap).toContainText('final Python passed on')
  await expect(trap).toContainText('The first Python got')
  await expect(trap.getByTestId('trap-example')).toContainText('If the trap is missed')

  await page.getByRole('navigation').first().getByRole('link', { name: 'Logic' }).click()
  await expect(page.getByText('6 of 6')).toBeVisible()
  await expect(page.getByTestId('logic-rule-r1')).toContainText('passed on')
  await expect(page.getByLabel('Boundary tests')).toContainText('both sides match')

  await page.getByRole('navigation').first().getByRole('link', { name: 'Review' }).click()
  const decision = page.getByTestId('review-state')
  await expect(decision).toHaveText('No decision yet.')
  await page.getByRole('region', { name: 'Decision' }).getByRole('button', { name: 'Accept' }).click()
  await expect(decision).toHaveText('Accepted.')

  // Someone else cannot open this run; an admin can, and sees who decided.
  const address = page.url()
  const signInAs = async (name: string, role: 'Developer' | 'Admin') => {
    await page.getByRole('button', { name: 'Sign out' }).click()
    await page.getByLabel('Your name').fill(name)
    await page.getByText(role, { exact: true }).click()
    await page.getByRole('button', { name: `Continue as ${role}` }).click()
    await expect(page.getByTestId('signed-in-as')).toContainText(name)
  }
  await signInAs('Ravi', 'Developer')
  await page.goto(address)
  await expect(page.getByRole('alert')).toContainText('started by someone else')
  await signInAs('Meera', 'Admin')
  await page.goto('/activity')
  await expect(page.getByRole('table', { name: 'Activity' }).locator('tbody tr').first()).toContainText('Accepted')
  await expect(page.getByRole('table', { name: 'People' })).toContainText('Test Developer')
})

test('upload page checks record width before sending', async ({ page }) => {
  await page.goto('/')
  const start = page.getByRole('button', { name: 'Start' })
  await page.getByLabel('COBOL file').setInputFiles(`${sample}/program.cbl`)
  const input = page.getByLabel('Input records file')

  await input.setInputFiles({ name: 'uneven.txt', mimeType: 'text/plain', buffer: Buffer.from('AAAA\nBBB\n') })
  await expect(page.getByText('Line 2 is 3 characters wide, but line 1 is 4.')).toBeVisible()
  await expect(start).toBeDisabled()

  await input.setInputFiles('backend/samples/atm/input.txt')
  await expect(page.getByText('the COBOL program reads 23-character records')).toBeVisible()
  await expect(start).toBeDisabled()

  await input.setInputFiles(`${sample}/input.txt`)
  await expect(page.getByText("200 records, 23 characters each. This matches the program's record.")).toBeVisible()
  await expect(start).toBeEnabled()
})

test('real backend: bad digits are refused with the line and field', async ({ page }) => {
  await page.goto('/')
  await page.getByLabel('COBOL file').setInputFiles(`${sample}/program.cbl`)
  await page.getByLabel('Input records file').setInputFiles({
    name: 'bad.txt',
    mimeType: 'text/plain',
    buffer: Buffer.from('FDA000005517250000725NY\nFDA00010551x250000725NY\n'),
  })
  await page.getByRole('button', { name: 'Start' }).click()
  await expect(page.getByRole('alert')).toContainText('Line 2 of the input file has')
  await expect(page.getByRole('alert')).toContainText('INVALID_INPUT')
})

test('offline fake is announced and refuses an unseen program', async ({ page }) => {
  const program = 'backend/tests/programs/locker'
  await page.goto('/')
  await expect(page.getByTestId('ai-badge')).toHaveText('Offline practice mode')
  await expect(page.getByText('Only the bundled samples can be converted')).toBeVisible()
  await page.getByLabel('COBOL file').setInputFiles(`${program}/program.cbl`)
  await page.getByLabel('Input records file').setInputFiles(`${program}/input.txt`)
  await page.getByRole('button', { name: 'Start' }).click()
  await expect(page.getByText('Offline practice mode can only port the bundled samples')).toBeVisible({ timeout: 110_000 })
})

test('an unknown address shows a message, not a blank page', async ({ page }) => {
  await page.goto('/no/such/page')
  await expect(page.getByRole('heading', { name: 'Page not found' })).toBeVisible()
  await page.goto('/jobs/j_nope')
  await expect(page.getByRole('alert')).toContainText('Job not found')
})
