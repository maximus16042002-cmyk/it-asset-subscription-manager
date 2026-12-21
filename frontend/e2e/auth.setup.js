import { expect, test as setup } from '@playwright/test'
import { ADMIN_STATE } from '../playwright.config.js'

// Demo Admin from db/seed.sql.
setup('sign in as the demo Admin', async ({ page }) => {
  await page.goto('/')
  await expect(page).toHaveURL(/\/login$/)
  await page.getByLabel('Username').fill('admin')
  await page.getByLabel('Password').fill('Admin@2026')
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('heading', { name: 'Technology Dashboard' })).toBeVisible()
  await page.context().storageState({ path: ADMIN_STATE })
})
