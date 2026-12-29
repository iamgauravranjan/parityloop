import { readFile } from 'node:fs/promises'
import { expect, test } from '@playwright/test'

test('a Gemini failure with a saved port shows it labelled as cached on every page', async ({ page }) => {
  await page.goto('/jobs/j_cached')
  const banner = page.getByRole('status', { name: 'Cached result' })
  await expect(banner).toContainText('cached')
  await expect(banner).toContainText('Gemini is overloaded right now.')
  await page.goto('/jobs/j_cached/parity')
  await expect(banner).toBeVisible()
})

test('a run that switched to a backup says so on every page', async ({ page }) => {
  const banner = page.getByRole('status', { name: 'Backup used' })
  await page.goto('/jobs/j_offline')
  await expect(banner).toContainText('was not written by Gemini')
  await expect(banner).toContainText('daily free quota is used up')
  await page.goto('/jobs/j_offline/parity')
  await expect(banner).toBeVisible()
  await page.goto('/jobs/j_backup')
  await expect(banner).toContainText('Switched to the backup model, gemini-3.1-flash-lite')
})

test('a Gemini failure without a saved port says nothing was verified', async ({ page }) => {
  await page.goto('/jobs/j_gemini_down')
  await expect(page.getByRole('alert')).toContainText('GEMINI_UNAVAILABLE')
  await expect(page.getByText('There is no cached port of this program')).toBeVisible()
  await expect(page.getByRole('link', { name: 'Upload another file' })).toBeVisible()
})

test('money impact and report download', async ({ page }) => {
  await page.goto('/jobs/j_repair_failed')
  await expect(page.getByRole('region', { name: 'Money impact' })).toContainText('₹1,25,430.75')
  const report = page.getByRole('region', { name: 'Verification report' })
  const [file] = await Promise.all([page.waitForEvent('download'), report.getByRole('button', { name: 'JSON' }).click()])
  expect(file.suggestedFilename()).toBe('parityloop-j_repair_failed.json')
  expect(await readFile(await file.path(), 'utf8')).toContain('not a proof of equivalence')
})
