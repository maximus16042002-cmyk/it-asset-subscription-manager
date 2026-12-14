import AxeBuilder from '@axe-core/playwright'
import { expect, test } from '@playwright/test'

async function checkAccessibility(page, pageName) {
  await expect(page.locator('.loading')).toHaveCount(0)
  const results = await new AxeBuilder({ page }).analyze()
  const blocking = results.violations.filter((v) => v.impact === 'serious' || v.impact === 'critical')
  expect(
    blocking,
    `Serious/critical accessibility violations on ${pageName}:\n${JSON.stringify(
      blocking.map((v) => ({
        id: v.id,
        impact: v.impact,
        description: v.description,
        targets: v.nodes.map((n) => n.target),
      })),
      null,
      2,
    )}`,
  ).toEqual([])
}

test('Accessibility scan across all 8 mandatory pages (no serious or critical violations)', async ({ page }) => {
  // 1. Dashboard
  await page.goto('/')
  await expect(page.locator('.stat')).toHaveCount(12)
  await expect(page.locator('#renewals table')).toBeVisible()
  await checkAccessibility(page, 'Dashboard')

  // 2. Employees
  await page.goto('/employees')
  await expect(page.locator('tbody tr').first()).toBeVisible()
  await checkAccessibility(page, 'Employees')

  // 3. IT Asset List
  await page.goto('/assets')
  await expect(page.locator('tbody tr').first()).toBeVisible()
  const firstAssetHref = await page.locator('tbody tr a').first().getAttribute('href')
  await checkAccessibility(page, 'IT Asset List')

  // 4. IT Asset Create
  await page.goto('/assets/new')
  await expect(page.locator('#asset_code')).toBeVisible()
  await checkAccessibility(page, 'IT Asset Create')

  // 5. IT Asset Detail
  await page.goto(firstAssetHref)
  await expect(page.getByRole('heading', { name: 'Details' })).toBeVisible()
  await checkAccessibility(page, 'IT Asset Detail')

  // 6. Subscription List
  await page.goto('/subscriptions')
  await expect(page.locator('tbody tr').first()).toBeVisible()
  const firstSubHref = await page.locator('tbody tr a').first().getAttribute('href')
  await checkAccessibility(page, 'Subscription List')

  // 7. Subscription Create
  await page.goto('/subscriptions/new')
  await expect(page.locator('#subscription_name')).toBeVisible()
  await checkAccessibility(page, 'Subscription Create')

  // 8. Subscription Detail
  await page.goto(firstSubHref)
  await expect(page.getByRole('heading', { name: 'Details' })).toBeVisible()
  await checkAccessibility(page, 'Subscription Detail')
})
