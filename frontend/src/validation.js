// Client-side checks that mirror the backend rules, so the user gets
// instant feedback. The backend checks everything again (never trust the client).
// Each function returns { fieldName: 'message' } — empty object means valid.

const required = (errors, values, fields) => {
  for (const [field, label] of fields) {
    if (values[field] === undefined || values[field] === null || String(values[field]).trim() === '') {
      errors[field] = `${label} is required`
    }
  }
}

export function validateEmployee(v) {
  const e = {}
  required(e, v, [['employee_id', 'Employee ID'], ['employee_name', 'Name'], ['email', 'Email'],
    ['department', 'Department']])
  if (v.email && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(String(v.email).trim())) e.email = 'Enter a valid email address'
  return e
}

export function validateAsset(v, today) {
  const e = {}
  required(e, v, [['asset_code', 'Asset ID'], ['asset_name', 'Asset name'], ['asset_category', 'Category'],
    ['brand', 'Brand'], ['model', 'Model'], ['serial_number', 'Serial number'], ['purchase_date', 'Purchase date'],
    ['purchase_price', 'Purchase price'], ['warranty_expiry_date', 'Warranty expiry date']])
  if (v.purchase_price !== '' && !(Number(v.purchase_price) > 0)) e.purchase_price = 'Purchase price must be greater than zero'
  if (v.purchase_date && v.warranty_expiry_date && v.warranty_expiry_date < v.purchase_date) {
    e.warranty_expiry_date = 'Warranty expiry cannot be earlier than the purchase date'
  }
  if (v.purchase_date && today && v.purchase_date > today) e.purchase_date = 'Purchase date cannot be in the future'
  return e
}

export function validateSubscription(v) {
  const e = {}
  required(e, v, [['subscription_name', 'Subscription name'], ['service_provider', 'Service provider'],
    ['subscription_category', 'Category'], ['subscription_cost', 'Cost'], ['billing_cycle', 'Billing cycle'],
    ['subscription_start_date', 'Start date'], ['next_renewal_date', 'Next renewal date'],
    ['total_licenses', 'Number of licenses'], ['used_licenses', 'Used licenses']])
  if (v.subscription_cost !== '' && !(Number(v.subscription_cost) > 0)) e.subscription_cost = 'Cost must be greater than zero'
  const total = Number(v.total_licenses)
  const used = Number(v.used_licenses)
  if (v.total_licenses !== '' && !(Number.isInteger(total) && total > 0)) e.total_licenses = 'Licenses must be a whole number greater than zero'
  if (v.used_licenses !== '' && !(Number.isInteger(used) && used >= 0)) e.used_licenses = 'Used licenses must be 0 or more'
  else if (!e.total_licenses && used > total) e.used_licenses = `Used licenses cannot exceed purchased licenses (${total})`
  if (v.subscription_start_date && v.next_renewal_date && v.next_renewal_date < v.subscription_start_date) {
    e.next_renewal_date = 'Next renewal cannot be earlier than the start date'
  }
  return e
}
