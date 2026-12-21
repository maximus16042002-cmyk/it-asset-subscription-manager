import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api, qs } from '../api'
import { useAuth } from '../auth'
import { useFetch } from '../hooks/useFetch'
import { useToast } from '../components/Toast'
import { EmptyState, ErrorBanner, ExportButton, Field, Loading, Modal, PageHeader, StatusBadge, TableWrap } from '../components/ui'
import { formatDate, formatINR } from '../format'
import { validateEmployee } from '../validation'

export default function Employees() {
  const toast = useToast()
  const { isAdmin } = useAuth()
  const [filters, setFilters] = useState({ department: '', status: '', search: '' })
  const [editing, setEditing] = useState(null) // null | 'new' | employee object
  const [viewing, setViewing] = useState(null) // employee whose assets are shown

  const list = useFetch('/employees' + qs(filters))
  const options = useFetch('/meta/options')
  const setFilter = (k) => (e) => setFilters((f) => ({ ...f, [k]: e.target.value }))

  async function save(payload) {
    if (editing === 'new') {
      const created = await api.post('/employees', payload)
      toast.success(`Employee ${created.employee_name} (${created.employee_id}) added`)
    } else {
      const updated = await api.patch(`/employees/${editing.id}`, payload)
      toast.success(`Employee ${updated.employee_name} updated`)
      if (payload.employment_status === 'Inactive' && updated.assigned_asset_count > 0) {
        toast.error(`${updated.employee_name} still holds ${updated.assigned_asset_count} asset(s). Unassign them if they are returned.`)
      }
    }
    setEditing(null)
    list.reload()
    options.reload() // a new department may have appeared
  }

  const items = list.data?.items || []
  const filtered = filters.department || filters.status || filters.search

  return (
    <>
      <PageHeader title="Employees" subtitle="People who can be assigned company IT assets"
        actions={<>
          <ExportButton path={'/employees/export' + qs(filters)} />
          {isAdmin && <button className="btn btn-primary" onClick={() => setEditing('new')}>+ Add employee</button>}
        </>} />

      <div className="filters card">
        <input type="search" placeholder="Search name, ID or email" value={filters.search}
          onChange={setFilter('search')} aria-label="Search employees" className="grow" />
        <select value={filters.department} onChange={setFilter('department')} aria-label="Filter by department">
          <option value="">All departments</option>
          {options.data?.departments.map((d) => <option key={d}>{d}</option>)}
        </select>
        <select value={filters.status} onChange={setFilter('status')} aria-label="Filter by status">
          <option value="">All statuses</option>
          {options.data?.employment_statuses.map((s) => <option key={s}>{s}</option>)}
        </select>
        {filtered && <button className="btn btn-link" onClick={() => setFilters({ department: '', status: '', search: '' })}>Clear</button>}
      </div>

      <ErrorBanner error={list.error} onRetry={list.reload} />
      {list.loading && !list.data ? <Loading /> : !list.error && (
        items.length === 0 ? (
          <EmptyState title={filtered ? 'No employees match these filters' : 'No employees yet'}
            hint={filtered ? 'Try clearing the filters.' : 'Add your first employee to start assigning assets.'} />
        ) : (
          <div className="card">
            <TableWrap>
              <table>
                <thead>
                  <tr><th>Employee ID</th><th>Name</th><th>Email</th><th>Department</th><th>Status</th>
                    <th className="num">Assets</th><th /></tr>
                </thead>
                <tbody>
                  {items.map((e) => (
                    <tr key={e.id}>
                      <td className="mono">{e.employee_id}</td>
                      <td>{e.employee_name}</td>
                      <td className="muted">{e.email}</td>
                      <td>{e.department}</td>
                      <td><StatusBadge value={e.employment_status} /></td>
                      <td className="num">
                        <button className="btn btn-link" onClick={() => setViewing(e)}>{e.assigned_asset_count}</button>
                      </td>
                      <td className="row-actions">
                        {isAdmin && <button className="btn btn-small" onClick={() => setEditing(e)}>Edit</button>}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </TableWrap>
            <p className="table-foot muted">{items.length} employee{items.length === 1 ? '' : 's'}</p>
          </div>
        )
      )}

      {editing && (
        <Modal title={editing === 'new' ? 'Add employee' : `Edit ${editing.employee_name}`} onClose={() => setEditing(null)}>
          <EmployeeForm initial={editing === 'new' ? undefined : editing} departments={options.data?.departments || []}
            onSubmit={save} onCancel={() => setEditing(null)} submitLabel={editing === 'new' ? 'Add employee' : 'Save changes'} />
        </Modal>
      )}

      {viewing && <AssignedAssets employee={viewing} onClose={() => setViewing(null)} />}
    </>
  )
}

function EmployeeForm({ initial, departments, onSubmit, onCancel, submitLabel }) {
  const [values, setValues] = useState({
    employee_id: '', employee_name: '', email: '', department: '', employment_status: 'Active', ...initial,
  })
  const [errors, setErrors] = useState({})
  const [formError, setFormError] = useState('')
  const [saving, setSaving] = useState(false)

  const set = (k) => (e) => { setValues((v) => ({ ...v, [k]: e.target.value })); setErrors((er) => ({ ...er, [k]: undefined })) }

  async function submit(e) {
    e.preventDefault()
    setFormError('')
    const found = validateEmployee(values)
    setErrors(found)
    if (Object.keys(found).length) return
    const { employee_id, employee_name, email, department, employment_status } = values
    setSaving(true)
    try {
      await onSubmit({ employee_id, employee_name, email: email.trim(), department, employment_status })
    } catch (err) {
      setErrors(err.fieldErrors || {})
      setFormError(err.message)
    } finally {
      setSaving(false)
    }
  }

  const input = (name, props) => (
    <input id={name} value={values[name]} onChange={set(name)} aria-invalid={!!errors[name]} {...props} />
  )

  return (
    <form className="form" onSubmit={submit} noValidate>
      {formError && <div className="alert alert-error" role="alert">{formError}</div>}
      <div className="form-grid two">
        <Field label="Employee ID" name="employee_id" error={errors.employee_id} required hint="Unique, e.g. EMP007">
          {input('employee_id', { placeholder: 'EMP007' })}
        </Field>
        <Field label="Full name" name="employee_name" error={errors.employee_name} required>{input('employee_name')}</Field>
        <Field label="Email" name="email" error={errors.email} required>{input('email', { type: 'email' })}</Field>
        <Field label="Department" name="department" error={errors.department} required>
          {input('department', { list: 'departments', placeholder: 'Engineering' })}
          <datalist id="departments">{departments.map((d) => <option key={d} value={d} />)}</datalist>
        </Field>
        <Field label="Employment status" name="employment_status" error={errors.employment_status}
          hint="Inactive employees cannot receive new assets">
          <select id="employment_status" value={values.employment_status} onChange={set('employment_status')}>
            <option>Active</option><option>Inactive</option>
          </select>
        </Field>
      </div>
      <div className="form-actions">
        <button type="button" className="btn" onClick={onCancel} disabled={saving}>Cancel</button>
        <button className="btn btn-primary" disabled={saving}>{saving ? 'Saving…' : submitLabel}</button>
      </div>
    </form>
  )
}

function AssignedAssets({ employee, onClose }) {
  const { data, loading, error } = useFetch(`/employees/${employee.id}`)
  return (
    <Modal title={`Assets assigned to ${employee.employee_name}`} onClose={onClose} width={640}>
      <ErrorBanner error={error} />
      {loading ? <Loading /> : data && (
        data.assigned_assets.length === 0 ? (
          <EmptyState title="No assets assigned" hint="Assign an asset from its detail page." />
        ) : (
          <TableWrap>
            <table>
              <thead><tr><th>Asset ID</th><th>Name</th><th>Category</th><th className="num">Price</th><th>Warranty</th></tr></thead>
              <tbody>
                {data.assigned_assets.map((a) => (
                  <tr key={a.id}>
                    <td className="mono"><Link to={`/assets/${a.id}`}>{a.asset_code}</Link></td>
                    <td>{a.asset_name}</td>
                    <td>{a.asset_category}</td>
                    <td className="num">{formatINR(a.purchase_price)}</td>
                    <td>{formatDate(a.warranty_expiry_date)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </TableWrap>
        )
      )}
    </Modal>
  )
}
