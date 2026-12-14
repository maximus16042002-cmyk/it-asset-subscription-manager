// Form used by both "Create subscription" and "Edit subscription".
import { useState } from 'react'
import { formatINR, todayIST } from '../format'
import { validateSubscription } from '../validation'
import { Field } from './ui'

const EMPTY = {
  subscription_name: '', service_provider: '', subscription_category: '', subscription_cost: '',
  billing_cycle: 'Monthly', subscription_start_date: todayIST(), next_renewal_date: '', total_licenses: '',
  used_licenses: '0', subscription_status: 'Active', auto_renewal: false, notes: '',
}

const MONTHS = { Monthly: 1, Quarterly: 3, 'Half-Yearly': 6, Yearly: 12 }

export default function SubscriptionForm({ initial, options, onSubmit, onCancel, submitLabel }) {
  const [values, setValues] = useState({ ...EMPTY, ...initial })
  const [errors, setErrors] = useState({})
  const [saving, setSaving] = useState(false)
  const [formError, setFormError] = useState('')

  const set = (field) => (e) => {
    const value = e.target.type === 'checkbox' ? e.target.checked : e.target.value
    setValues((v) => ({ ...v, [field]: value }))
    setErrors((er) => ({ ...er, [field]: undefined }))
  }

  async function handleSubmit(e) {
    e.preventDefault()
    setFormError('')
    const found = validateSubscription(values)
    setErrors(found)
    if (Object.keys(found).length) return
    setSaving(true)
    try {
      // Only the form's own fields: `values` also holds read-only fields
      // (id, computed costs, renewal history) when editing, which the API rejects.
      const fields = Object.fromEntries(Object.keys(EMPTY).map((k) => [k, values[k]]))
      await onSubmit({
        ...fields,
        subscription_cost: Number(values.subscription_cost),
        total_licenses: Number(values.total_licenses),
        used_licenses: Number(values.used_licenses),
        notes: values.notes?.trim() || null,
      })
    } catch (err) {
      setErrors(err.fieldErrors || {})
      setFormError(err.message)
    } finally {
      setSaving(false)
    }
  }

  const input = (name, props = {}) => (
    <input id={name} name={name} value={values[name] ?? ''} onChange={set(name)}
      aria-invalid={!!errors[name]} aria-describedby={errors[name] ? `${name}-error` : undefined} {...props} />
  )

  // Live preview of the calculated costs (the server calculates the real values).
  const cost = Number(values.subscription_cost)
  const months = MONTHS[values.billing_cycle]
  const preview = cost > 0 && months ? { monthly: cost / months, annual: cost * (12 / months) } : null

  return (
    <form className="form" onSubmit={handleSubmit} noValidate>
      {formError && <div className="alert alert-error" role="alert">{formError}</div>}

      <div className="form-grid">
        <Field label="Subscription name" name="subscription_name" error={errors.subscription_name} required>
          {input('subscription_name', { placeholder: 'Google Workspace' })}
        </Field>
        <Field label="Service provider" name="service_provider" error={errors.service_provider} required>
          {input('service_provider', { placeholder: 'Google' })}
        </Field>
        <Field label="Category" name="subscription_category" error={errors.subscription_category} required>
          <select id="subscription_category" value={values.subscription_category} onChange={set('subscription_category')}>
            <option value="">Select category</option>
            {options?.subscription_categories.map((c) => <option key={c}>{c}</option>)}
          </select>
        </Field>
        <Field label="Cost per billing cycle (₹)" name="subscription_cost" error={errors.subscription_cost} required
          hint={preview ? `≈ ${formatINR(preview.monthly)}/month · ${formatINR(preview.annual)}/year` : undefined}>
          {input('subscription_cost', { type: 'number', min: '0.01', step: '0.01', inputMode: 'decimal' })}
        </Field>
        <Field label="Billing cycle" name="billing_cycle" error={errors.billing_cycle} required>
          <select id="billing_cycle" value={values.billing_cycle} onChange={set('billing_cycle')}>
            {options?.billing_cycles.map((c) => <option key={c}>{c}</option>)}
          </select>
        </Field>
        <Field label="Status" name="subscription_status" error={errors.subscription_status}>
          <select id="subscription_status" value={values.subscription_status} onChange={set('subscription_status')}>
            {options?.subscription_statuses.map((c) => <option key={c}>{c}</option>)}
          </select>
        </Field>
        <Field label="Start date" name="subscription_start_date" error={errors.subscription_start_date} required>
          {input('subscription_start_date', { type: 'date' })}
        </Field>
        <Field label="Next renewal date" name="next_renewal_date" error={errors.next_renewal_date} required>
          {input('next_renewal_date', { type: 'date', min: values.subscription_start_date || undefined })}
        </Field>
        <Field label="Number of licenses" name="total_licenses" error={errors.total_licenses} required>
          {input('total_licenses', { type: 'number', min: '1', step: '1', inputMode: 'numeric' })}
        </Field>
        <Field label="Used licenses" name="used_licenses" error={errors.used_licenses} required>
          {input('used_licenses', { type: 'number', min: '0', step: '1', inputMode: 'numeric',
            max: values.total_licenses || undefined })}
        </Field>
      </div>

      <label className="checkbox">
        <input type="checkbox" checked={!!values.auto_renewal} onChange={set('auto_renewal')} />
        Auto-renewal enabled <span className="muted">(informational only, no payment is made)</span>
      </label>

      <Field label="Additional notes" name="notes" error={errors.notes}>
        <textarea id="notes" rows={3} value={values.notes ?? ''} onChange={set('notes')} />
      </Field>

      <div className="form-actions">
        {onCancel && <button type="button" className="btn" onClick={onCancel} disabled={saving}>Cancel</button>}
        <button type="submit" className="btn btn-primary" disabled={saving}>{saving ? 'Saving…' : submitLabel}</button>
      </div>
    </form>
  )
}
