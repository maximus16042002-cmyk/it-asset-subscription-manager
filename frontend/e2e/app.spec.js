import { expect, test } from '@playwright/test'

const runTag = Date.now().toString(36).slice(-6)
let seq = 0
const uid = (prefix) => `${prefix}-${runTag}-${++seq}`

const inr = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 2 })
const inrWhole = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 0 })

test.describe('IT Asset & Subscription Manager E2E', () => {
  test('1. Dashboard loads and summary cards match /dashboard/summary API', async ({ page }) => {
    const summaryPromise = page.waitForResponse(
      (res) => res.url().endsWith('/dashboard/summary') && res.request().method() === 'GET' && res.status() === 200,
    )
    await page.goto('/')
    const summaryRes = await summaryPromise
    const summary = await summaryRes.json()

    await expect(page.getByRole('heading', { name: 'Technology Dashboard' })).toBeVisible()

    const expectedCards = [
      ['Total IT assets', String(summary.total_assets)],
      ['Assigned', String(summary.assigned_assets)],
      ['Available', String(summary.available_assets)],
      ['Under maintenance', String(summary.under_maintenance_assets)],
      ['Total purchase value', inrWhole.format(summary.total_asset_purchase_value)],
      ['Warranty ending ≤ 30 days', String(summary.warranties_expiring_30_days)],
      ['Active subscriptions', String(summary.active_subscriptions)],
      ['Monthly expense (est.)', inr.format(summary.monthly_subscription_expense)],
      ['Annual expense (est.)', inr.format(summary.annual_subscription_expense)],
      ['Renewing ≤ 30 days', String(summary.subscriptions_renewing_30_days)],
      ['Unused licenses', String(summary.total_unused_licenses)],
      ['Unused license cost / month', inr.format(summary.monthly_unused_license_cost)],
    ]

    for (const [label, value] of expectedCards) {
      const card = page.locator('.stat').filter({ has: page.locator('.stat-label', { hasText: label }) })
      await expect(card).toBeVisible()
      await expect(card.locator('.stat-value')).toHaveText(value)
    }
  })

  test('2. Add employee and verify duplicate employee ID / email error handling', async ({ page }) => {
    const empCode = uid('E2E').toUpperCase()
    const empEmail = `${empCode.toLowerCase()}@example.com`

    await page.goto('/employees')
    await page.getByRole('button', { name: '+ Add employee' }).click()

    const dialog = page.getByRole('dialog', { name: 'Add employee' })
    await dialog.locator('#employee_id').fill(empCode)
    await dialog.locator('#employee_name').fill(`Tester ${empCode}`)
    await dialog.locator('#email').fill(empEmail)
    await dialog.locator('#department').fill('Engineering')
    await dialog.getByRole('button', { name: 'Add employee' }).click()

    await expect(dialog).toBeHidden()
    await expect(page.locator('tbody tr', { hasText: empCode })).toBeVisible()

    // Duplicate employee ID (case-insensitive)
    await page.getByRole('button', { name: '+ Add employee' }).click()
    const dupIdDialog = page.getByRole('dialog', { name: 'Add employee' })
    await dupIdDialog.locator('#employee_id').fill(empCode.toLowerCase())
    await dupIdDialog.locator('#employee_name').fill('Dup ID')
    await dupIdDialog.locator('#email').fill(`other-${empEmail}`)
    await dupIdDialog.locator('#department').fill('Engineering')
    await dupIdDialog.getByRole('button', { name: 'Add employee' }).click()
    await expect(dupIdDialog.getByRole('alert')).toContainText('already in use')

    // Duplicate email (case-insensitive)
    await dupIdDialog.locator('#employee_id').fill(uid('E2E').toUpperCase())
    await dupIdDialog.locator('#email').fill(empEmail.toUpperCase())
    await dupIdDialog.getByRole('button', { name: 'Add employee' }).click()
    await expect(dupIdDialog.getByRole('alert')).toContainText('already in use')
    await dupIdDialog.getByRole('button', { name: 'Cancel' }).click()
  })

  test('3. Register asset (Available), assign to active employee, unassign, and view history', async ({ page }) => {
    const empCode = uid('ACT').toUpperCase()
    const empName = `Active ${empCode}`
    await page.goto('/employees')
    await page.getByRole('button', { name: '+ Add employee' }).click()
    const empModal = page.getByRole('dialog', { name: 'Add employee' })
    await empModal.locator('#employee_id').fill(empCode)
    await empModal.locator('#employee_name').fill(empName)
    await empModal.locator('#email').fill(`${empCode.toLowerCase()}@example.com`)
    await empModal.locator('#department').fill('Operations')
    await empModal.getByRole('button', { name: 'Add employee' }).click()
    await expect(empModal).toBeHidden()

    const assetCode = uid('AST').toUpperCase()
    await page.goto('/assets/new')
    await page.locator('#asset_code').fill(assetCode)
    await page.locator('#asset_name').fill(`Laptop ${assetCode}`)
    await page.locator('#asset_category').selectOption('Laptop')
    await page.locator('#brand').fill('Lenovo')
    await page.locator('#model').fill('ThinkPad E14')
    await page.locator('#serial_number').fill(`SN-${assetCode}`)
    await page.locator('#purchase_date').fill('2026-01-10')
    await page.locator('#purchase_price').fill('75000')
    await page.locator('#warranty_expiry_date').fill('2028-01-10')
    await page.getByRole('button', { name: 'Register asset' }).click()

    await expect(page).toHaveURL(/\/assets\/\d+$/)
    await expect(page.locator('.page-header .badge')).toHaveText('Available')

    // Assign to active employee
    await page.getByRole('button', { name: 'Assign to employee' }).click()
    const assignDialog = page.getByRole('dialog', { name: `Assign ${assetCode}` })
    const activeOption = assignDialog.locator('#employee option', { hasText: empCode })
    await expect(activeOption).toHaveCount(1)
    const empValue = await activeOption.getAttribute('value')
    await assignDialog.locator('#employee').selectOption(empValue)
    await assignDialog.getByRole('button', { name: 'Assign' }).click()

    await expect(assignDialog).toBeHidden()
    await expect(page.locator('.page-header .badge')).toHaveText('Assigned')
    await expect(page.locator('.holder')).toContainText(empName)

    const historySection = page.locator('section', { has: page.getByRole('heading', { name: 'Assignment history' }) })
    await expect(historySection.locator('tbody tr')).toHaveCount(1)
    await expect(historySection.locator('tbody tr').first()).toContainText(empCode)
    await expect(historySection.locator('tbody tr').first()).toContainText('Current')

    // Unassign
    await page.getByRole('button', { name: 'Unassign' }).click()
    const confirmDialog = page.getByRole('dialog', { name: 'Unassign asset?' })
    await confirmDialog.getByRole('button', { name: 'Unassign' }).click()

    await expect(confirmDialog).toBeHidden()
    await expect(page.locator('.page-header .badge')).toHaveText('Available')
    await expect(historySection.locator('tbody tr').first()).not.toContainText('Current')
  })

  test('4. Inactive employee is not offered in the assign dialog', async ({ page }) => {
    const inactiveCode = uid('INA').toUpperCase()
    const inactiveName = `Inactive ${inactiveCode}`
    await page.goto('/employees')
    await page.getByRole('button', { name: '+ Add employee' }).click()
    const empModal = page.getByRole('dialog', { name: 'Add employee' })
    await empModal.locator('#employee_id').fill(inactiveCode)
    await empModal.locator('#employee_name').fill(inactiveName)
    await empModal.locator('#email').fill(`${inactiveCode.toLowerCase()}@example.com`)
    await empModal.locator('#department').fill('Finance')
    await empModal.locator('#employment_status').selectOption('Inactive')
    await empModal.getByRole('button', { name: 'Add employee' }).click()
    await expect(empModal).toBeHidden()

    const assetCode = uid('AST').toUpperCase()
    await page.goto('/assets/new')
    await page.locator('#asset_code').fill(assetCode)
    await page.locator('#asset_name').fill(`Monitor ${assetCode}`)
    await page.locator('#asset_category').selectOption('Monitor')
    await page.locator('#brand').fill('Dell')
    await page.locator('#model').fill('P2422H')
    await page.locator('#serial_number').fill(`SN-${assetCode}`)
    await page.locator('#purchase_date').fill('2026-01-15')
    await page.locator('#purchase_price').fill('18000')
    await page.locator('#warranty_expiry_date').fill('2028-01-15')
    await page.getByRole('button', { name: 'Register asset' }).click()

    await expect(page).toHaveURL(/\/assets\/\d+$/)
    await page.getByRole('button', { name: 'Assign to employee' }).click()
    const assignDialog = page.getByRole('dialog', { name: `Assign ${assetCode}` })
    await expect(assignDialog.locator('#employee')).toBeVisible()
    await expect(assignDialog.locator('#employee option', { hasText: inactiveCode })).toHaveCount(0)
    await assignDialog.getByRole('button', { name: 'Cancel' }).click()
  })

  test('5. Create subscription and highlight under-50% license utilization as Low', async ({ page }) => {
    const subName = uid('LowSub')
    await page.goto('/subscriptions/new')
    await page.locator('#subscription_name').fill(subName)
    await page.locator('#service_provider').fill('TestVendor')
    await page.locator('#subscription_category').selectOption('Developer Tools')
    await page.locator('#subscription_cost').fill('5000')
    await page.locator('#billing_cycle').selectOption('Monthly')
    await page.locator('#subscription_start_date').fill('2026-02-01')
    await page.locator('#next_renewal_date').fill('2026-03-01')
    await page.locator('#total_licenses').fill('10')
    await page.locator('#used_licenses').fill('3')
    await page.getByRole('button', { name: 'Add subscription' }).click()

    await expect(page).toHaveURL(/\/subscriptions\/\d+$/)
    await page.goto('/subscriptions')
    const row = page.locator('tbody tr', { hasText: subName })
    await expect(row).toBeVisible()
    await expect(row).toHaveClass(/row-low/)
    await expect(row).toContainText('30% · Low')
  })

  test('6. Renew Active subscription moves next renewal date by one billing cycle', async ({ page }) => {
    const subName = uid('RenewSub')
    await page.goto('/subscriptions/new')
    await page.locator('#subscription_name').fill(subName)
    await page.locator('#service_provider').fill('RenewalVendor')
    await page.locator('#subscription_category').selectOption('Productivity Software')
    await page.locator('#subscription_cost').fill('12000')
    await page.locator('#billing_cycle').selectOption('Quarterly')
    await page.locator('#subscription_start_date').fill('2026-01-15')
    await page.locator('#next_renewal_date').fill('2026-01-15')
    await page.locator('#total_licenses').fill('10')
    await page.locator('#used_licenses').fill('8')
    await page.getByRole('button', { name: 'Add subscription' }).click()

    await expect(page).toHaveURL(/\/subscriptions\/\d+$/)
    await page.getByRole('button', { name: 'Renew' }).click()
    const confirmDialog = page.getByRole('dialog', { name: 'Renew subscription?' })
    await confirmDialog.getByRole('button', { name: 'Renew' }).click()
    await expect(confirmDialog).toBeHidden()

    await expect(page.locator('.info-grid')).toContainText('15 Apr 2026')
    const history = page.locator('section', { has: page.getByRole('heading', { name: 'Renewal history' }) })
    await expect(history.locator('tbody tr')).toHaveCount(1)
    await expect(history.locator('tbody tr').first()).toContainText('15 Jan 2026')
    await expect(history.locator('tbody tr').first()).toContainText('15 Apr 2026')
  })

  test('7. Edit asset details/notes and subscription cost persist after reload', async ({ page }) => {
    const assetCode = uid('EDIT').toUpperCase()
    await page.goto('/assets/new')
    await page.locator('#asset_code').fill(assetCode)
    await page.locator('#asset_name').fill(`Edit Asset ${assetCode}`)
    await page.locator('#asset_category').selectOption('Accessories')
    await page.locator('#brand').fill('Logitech')
    await page.locator('#model').fill('MX Master')
    await page.locator('#serial_number').fill(`SN-${assetCode}`)
    await page.locator('#purchase_date').fill('2026-02-01')
    await page.locator('#purchase_price').fill('8500')
    await page.locator('#warranty_expiry_date').fill('2027-02-01')
    await page.getByRole('button', { name: 'Register asset' }).click()
    await expect(page).toHaveURL(/\/assets\/\d+$/)

    await page.getByRole('button', { name: 'Edit details' }).click()
    await page.locator('#brand').fill('Logitech Pro')
    await page.locator('#notes').fill(`Persisted note ${assetCode}`)
    await page.getByRole('button', { name: 'Save changes' }).click()
    await expect(page.locator('.info-grid')).toContainText('Logitech Pro')

    await page.reload()
    await expect(page.locator('.info-grid')).toContainText('Logitech Pro')
    await expect(page.locator('.notes')).toContainText(`Persisted note ${assetCode}`)

    const subName = uid('EditSub')
    await page.goto('/subscriptions/new')
    await page.locator('#subscription_name').fill(subName)
    await page.locator('#service_provider').fill('EditVendor')
    await page.locator('#subscription_category').selectOption('Security')
    await page.locator('#subscription_cost').fill('4000')
    await page.locator('#billing_cycle').selectOption('Monthly')
    await page.locator('#subscription_start_date').fill('2026-02-01')
    await page.locator('#next_renewal_date').fill('2026-03-01')
    await page.locator('#total_licenses').fill('5')
    await page.locator('#used_licenses').fill('5')
    await page.getByRole('button', { name: 'Add subscription' }).click()
    await expect(page).toHaveURL(/\/subscriptions\/\d+$/)

    await page.getByRole('button', { name: 'Edit details' }).click()
    await page.locator('#subscription_cost').fill('6500')
    await page.getByRole('button', { name: 'Save changes' }).click()
    await expect(page.locator('.metric-row')).toContainText('₹6,500.00')

    await page.reload()
    await expect(page.locator('.metric-row')).toContainText('₹6,500.00')
  })

  test('8. Asset list filters, sorting, search (literal %), and sidebar search reset', async ({ page }) => {
    const tag = uid('FLT').toUpperCase()
    const createViaApi = async (code, category, price) => {
      await page.goto('/assets/new')
      await page.locator('#asset_code').fill(code)
      await page.locator('#asset_name').fill(`${category} ${tag}`)
      await page.locator('#asset_category').selectOption(category)
      await page.locator('#brand').fill('BrandX')
      await page.locator('#model').fill('ModelX')
      await page.locator('#serial_number').fill(`SER-${code}`)
      await page.locator('#purchase_date').fill('2026-02-05')
      await page.locator('#purchase_price').fill(String(price))
      await page.locator('#warranty_expiry_date').fill('2028-02-05')
      await page.getByRole('button', { name: 'Register asset' }).click()
      await expect(page).toHaveURL(/\/assets\/\d+$/)
    }

    const lapCode = `${tag}-L`
    const monCode = `${tag}-M`
    await createViaApi(lapCode, 'Laptop', 95000)
    await createViaApi(monCode, 'Monitor', 15000)

    await page.goto('/assets')
    await page.getByLabel('Category').selectOption('Laptop')
    await page.getByLabel('Status').selectOption('Available')
    await page.getByLabel('Sort').selectOption('purchase_price:desc')

    await expect(page.locator('tbody tr', { hasText: lapCode })).toBeVisible()
    await expect(page.locator('tbody tr', { hasText: monCode })).toHaveCount(0)

    const priceTexts = await page.locator('tbody tr td:nth-child(5)').allTextContents()
    const prices = priceTexts.map((t) => Number(t.replace(/[₹,\s]/g, '')))
    for (let i = 1; i < prices.length; i++) {
      expect(prices[i]).toBeLessThanOrEqual(prices[i - 1])
    }

    // Clear filters, search by unique serial right away (verifies Clear isn't overwritten by stale params),
    // then test literal '%' search finds nothing
    await page.getByRole('button', { name: 'Clear' }).click()
    const searchInput = page.getByLabel('Search assets')
    await searchInput.fill(`SER-${monCode}`)
    await expect(page.getByLabel('Category')).toHaveValue('')
    await expect(page.getByLabel('Status')).toHaveValue('')
    await expect(page.locator('tbody tr')).toHaveCount(1)
    await expect(page.locator('tbody tr').first()).toContainText(monCode)

    await searchInput.fill('%')
    await expect(page.getByText('No assets match these filters')).toBeVisible()

    // Clicking sidebar IT Assets link clears both URL search param and search input
    await searchInput.fill(tag)
    await expect(page).toHaveURL(new RegExp(`search=${tag}`))
    await page.getByRole('navigation', { name: 'Main' }).getByRole('link', { name: 'IT Assets' }).click()
    await expect(page).toHaveURL(/\/assets$/)
    await expect(searchInput).toHaveValue('')
  })

  test('10. Client-side validation errors appear for empty required fields on asset and subscription forms', async ({ page }) => {
    await page.goto('/assets/new')
    await page.getByRole('button', { name: 'Register asset' }).click()
    for (const msg of [
      'Asset ID is required',
      'Asset name is required',
      'Category is required',
      'Brand is required',
      'Model is required',
      'Serial number is required',
      'Purchase date is required',
      'Purchase price is required',
      'Warranty expiry date is required',
    ]) {
      await expect(page.locator('.field-error', { hasText: msg })).toBeVisible()
    }

    await page.goto('/subscriptions/new')
    await page.getByRole('button', { name: 'Add subscription' }).click()
    for (const msg of [
      'Subscription name is required',
      'Service provider is required',
      'Category is required',
      'Cost is required',
      'Next renewal date is required',
      'Number of licenses is required',
    ]) {
      await expect(page.locator('.field-error', { hasText: msg })).toBeVisible()
    }
  })
})
