// Form used by both "Create asset" and "Edit asset".
import { useState } from 'react'
import { useFetch } from '../hooks/useFetch'
import { todayIST } from '../format'
import { validateAsset } from '../validation'
import { Field } from './ui'

const EMPTY = {
  asset_code: '', asset_name: '', asset_category: '', brand: '', model: '', serial_number: '',
  purchase_date: '', purchase_price: '', warranty_expiry_date: '', asset_status: 'Available',
  assigned_employee_id: '', notes: '',
}

/**
 * mode = 'create' shows the optional "assign to" picker.
 * mode = 'edit' leaves assignment to the Assign / Unassign buttons.
 * onSubmit(payload) must return a promise; if it throws an ApiError,
 * the server's field messages are shown under the matching inputs.
 */
export default function AssetForm({ initial, mode = 'create', options, onSubmit, onCancel, submitLabel }) {
  const [values, setValues] = useState({ ...EMPTY, ...initial })
  const [errors, setErrors] = useState({})
  const [saving, setSaving] = useState(false)
  const [formError, setFormError] = useState('')
  const today = todayIST()
  const { data: employees } = useFetch(mode === 'create' ? '/employees?status=Active' : null)

  const set = (field) => (e) => {
    setValues((v) => ({ ...v, [field]: e.target.value }))
    setErrors((er) => ({ ...er, [field]: undefined }))
  }

  async function handleSubmit(e) {
    e.preventDefault()
    setFormError('')
    const found = validateAsset(values, today)
    setErrors(found)
    if (Object.keys(found).length) return

    // Send only the form's own fields. `values` also holds read-only fields from
    // the loaded asset (id, created_at, ...), which the API rejects.
    const fields = Object.fromEntries(Object.keys(EMPTY).map((k) => [k, values[k]]))
    const payload = {
      ...fields,
      purchase_price: Number(values.purchase_price),
      notes: (values.notes ?? '').trim() || null,
    }
    if (mode === 'create') {
      payload.assigned_employee_id = values.assigned_employee_id ? Number(values.assigned_employee_id) : null
      if (payload.assigned_employee_id) delete payload.asset_status // becomes Assigned automatically
    } else {
      delete payload.assigned_employee_id
      if (payload.asset_status === 'Assigned') delete payload.asset_status
    }

    setSaving(true)
    try {
      await onSubmit(payload)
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

  const isAssigned = initial?.asset_status === 'Assigned'
  // Status choices: 'Assigned' is never picked by hand.
  const statusChoices = (options?.asset_statuses || []).filter((s) => s !== 'Assigned')

  return (
    <form className="form" onSubmit={handleSubmit} noValidate>
      {formError && <div className="alert alert-error" role="alert">{formError}</div>}

      <div className="form-grid">
        <Field label="Asset ID" name="asset_code" error={errors.asset_code} required hint="Unique, e.g. AST-LAP-010">
          {input('asset_code', { placeholder: 'AST-LAP-010' })}
        </Field>
        <Field label="Asset name" name="asset_name" error={errors.asset_name} required>
          {input('asset_name', { placeholder: 'MacBook Air 13' })}
        </Field>
        <Field label="Category" name="asset_category" error={errors.asset_category} required>
          <select id="asset_category" value={values.asset_category} onChange={set('asset_category')}>
            <option value="">Select category</option>
            {options?.asset_categories.map((c) => <option key={c}>{c}</option>)}
          </select>
        </Field>
        <Field label="Brand" name="brand" error={errors.brand} required>{input('brand')}</Field>
        <Field label="Model" name="model" error={errors.model} required>{input('model')}</Field>
        <Field label="Serial number" name="serial_number" error={errors.serial_number} required>
          {input('serial_number')}
        </Field>
        <Field label="Purchase date" name="purchase_date" error={errors.purchase_date} required>
          {input('purchase_date', { type: 'date', max: today })}
        </Field>
        <Field label="Purchase price (₹)" name="purchase_price" error={errors.purchase_price} required>
          {input('purchase_price', { type: 'number', min: '0.01', step: '0.01', inputMode: 'decimal' })}
        </Field>
        <Field label="Warranty expiry date" name="warranty_expiry_date" error={errors.warranty_expiry_date} required>
          {input('warranty_expiry_date', { type: 'date', min: values.purchase_date || undefined })}
        </Field>

        {mode === 'create' ? (
          <>
            <Field label="Status" name="asset_status" error={errors.asset_status}
              hint={values.assigned_employee_id ? 'Will be set to Assigned' : 'New assets are Available by default'}>
              <select id="asset_status" value={values.asset_status} onChange={set('asset_status')}
                disabled={!!values.assigned_employee_id}>
                {statusChoices.map((s) => <option key={s}>{s}</option>)}
              </select>
            </Field>
            <Field label="Assign to (optional)" name="assigned_employee_id" error={errors.assigned_employee_id}
              hint="Only active employees are listed">
              <select id="assigned_employee_id" value={values.assigned_employee_id}
                onChange={set('assigned_employee_id')} disabled={values.asset_status !== 'Available'}>
                <option value="">Not assigned</option>
                {employees?.items.map((e) => (
                  <option key={e.id} value={e.id}>{e.employee_name} ({e.employee_id})</option>
                ))}
              </select>
            </Field>
          </>
        ) : (
          <Field label="Status" name="asset_status" error={errors.asset_status}
            hint={isAssigned ? 'Unassign the asset before changing its status' : 'Use the Assign button to assign it'}>
            <select id="asset_status" value={values.asset_status} onChange={set('asset_status')} disabled={isAssigned}>
              {isAssigned && <option>Assigned</option>}
              {statusChoices.map((s) => <option key={s}>{s}</option>)}
            </select>
          </Field>
        )}
      </div>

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
