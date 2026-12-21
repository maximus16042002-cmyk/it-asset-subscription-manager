import { expect, test } from '@playwright/test'

const signedOut = { storageState: { cookies: [], origins: [] } }

async function signIn(page, username, password) {
  await page.goto('/login')
  await page.getByLabel('Username').fill(username)
  await page.getByLabel('Password').fill(password)
  await page.getByRole('button', { name: 'Sign in' }).click()
}

test.describe('Sign-in and roles', () => {
  test.use(signedOut)

  test('11. Wrong password shows an error; signed-out visitors are sent to sign in', async ({ page }) => {
    await page.goto('/assets')
    await expect(page).toHaveURL(/\/login$/)
    await signIn(page, 'admin', 'not-the-password')
    await expect(page.getByRole('alert')).toHaveText('Wrong username or password')
    await expect(page).toHaveURL(/\/login$/)
  })

  test('12. Viewer can read everything but sees no edit actions, and cannot open admin pages', async ({ page }) => {
    await signIn(page, 'viewer', 'Viewer@2026')
    await expect(page.getByRole('heading', { name: 'Technology Dashboard' })).toBeVisible()
    await expect(page.getByText('Viewer (read only)')).toBeVisible()
    await expect(page.getByRole('link', { name: 'Users', exact: true })).toHaveCount(0)

    await page.getByRole('link', { name: 'IT Assets', exact: true }).click()
    await expect(page.getByRole('button', { name: 'Export CSV' })).toBeVisible()
    await expect(page.getByRole('link', { name: '+ Register asset' })).toHaveCount(0)
    await page.locator('tbody tr a').first().click()
    await expect(page.getByRole('heading', { name: 'Details' })).toBeVisible()
    await expect(page.getByRole('button', { name: 'Edit details' })).toHaveCount(0)
    await expect(page.getByRole('heading', { name: 'Change status' })).toHaveCount(0)
    await expect(page.getByRole('img', { name: /QR code/ })).toBeVisible()

    await page.goto('/assets/new')
    await expect(page).toHaveURL(/\/$/)

    await page.getByRole('button', { name: 'Sign out' }).click()
    await expect(page).toHaveURL(/\/login$/)
  })
})

test('13. Export CSV downloads the filtered asset list', async ({ page }) => {
  await page.goto('/assets?status=Available')
  await expect(page.locator('tbody tr').first()).toBeVisible()
  const rows = await page.locator('tbody tr').count()
  const downloadPromise = page.waitForEvent('download')
  await page.getByRole('button', { name: 'Export CSV' }).click()
  const download = await downloadPromise
  expect(download.suggestedFilename()).toMatch(/^assets-\d{4}-\d{2}-\d{2}\.csv$/)
  const text = (await (await download.createReadStream()).toArray()).join('')
  const lines = text.replace(/^\uFEFF/, '').trim().split(/\r?\n/)
  expect(lines[0]).toContain('Asset ID,Asset Name')
  expect(lines.length - 1).toBe(rows)
  expect(lines.slice(1).every((l) => l.includes(',Available,'))).toBe(true)
})

test('14. Budget page: set a budget, see status, and cost-saving suggestions', async ({ page }) => {
  await page.goto('/budget')
  await expect(page.getByRole('heading', { name: 'Budget & Savings' })).toBeVisible()
  // A random far-future month, so re-runs against the same database start with no budget.
  const month = `${2040 + Math.floor(Math.random() * 60)}-${String(1 + Math.floor(Math.random() * 12)).padStart(2, '0')}`
  await page.getByLabel('Month').fill(month)
  await expect(page.getByText('Not set')).toBeVisible()
  await page.getByRole('button', { name: 'Set budget' }).click()
  await page.getByLabel('Budget amount (INR)').fill('1')
  await page.getByRole('button', { name: 'Save budget' }).click()
  await expect(page.locator('.badge', { hasText: 'Over budget' })).toBeVisible()
  await page.getByRole('button', { name: 'Change budget' }).click()
  await page.getByLabel('Budget amount (INR)').fill('99999999')
  await page.getByRole('button', { name: 'Save budget' }).click()
  await expect(page.locator('.badge', { hasText: 'Under budget' })).toBeVisible()

  await expect(page.locator('.rec').first()).toBeVisible()
  await expect(page.getByText(/could save about/)).toBeVisible()
})
