import { expect, test } from '@playwright/test'

test('9. Phone viewport (375x812): dashboard does not scroll horizontally', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'Technology Dashboard' })).toBeVisible()
  await expect(page.locator('.stat')).toHaveCount(12)
  await expect(page.locator('.loading')).toHaveCount(0)

  const metrics = await page.evaluate(() => ({
    scrollWidth: document.documentElement.scrollWidth,
    innerWidth: window.innerWidth,
  }))
  expect(metrics.scrollWidth).toBeLessThanOrEqual(metrics.innerWidth)

  // Mobile menu button toggles navigation drawer
  await page.getByRole('button', { name: 'Toggle menu' }).click()
  await expect(page.locator('.sidebar.open')).toBeVisible()
  await page.locator('.scrim').click()
  await expect(page.locator('.sidebar.open')).toHaveCount(0)
})
