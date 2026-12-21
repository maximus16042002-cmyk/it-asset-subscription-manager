import { useState } from 'react'
import { api } from '../api'
import { useAuth } from '../auth'
import { useToast } from '../components/Toast'
import { EmptyState, ErrorBanner, Field, Loading, Modal, PageHeader, StatusBadge, TableWrap } from '../components/ui'
import { formatDate } from '../format'
import { useFetch } from '../hooks/useFetch'

// Admin-only: who can sign in, and what they can do.
export default function Users() {
  const { user: me } = useAuth()
  const toast = useToast()
  const list = useFetch('/users')
  const [editing, setEditing] = useState(null) // null | 'new' | user
  const items = list.data?.items || []

  async function save(payload) {
    if (editing === 'new') {
      const u = await api.post('/users', payload)
      toast.success(`User ${u.username} created`)
    } else {
      await api.patch(`/users/${editing.id}`, payload)
      toast.success(`${editing.username} updated`)
    }
    setEditing(null)
    list.reload()
  }

  return (
    <>
      <PageHeader title="Users" subtitle="Admins can change data. Viewers can only look."
        actions={<button className="btn btn-primary" onClick={() => setEditing('new')}>+ Add user</button>} />
      <ErrorBanner error={list.error} onRetry={list.reload} />
      {list.loading && !list.data ? <Loading /> : items.length === 0 ? <EmptyState title="No users" /> : (
        <div className="card">
          <TableWrap>
            <table>
              <thead><tr><th>Username</th><th>Name</th><th>Role</th><th>Status</th><th>Created</th><th /></tr></thead>
              <tbody>
                {items.map((u) => (
                  <tr key={u.id}>
                    <td className="mono">{u.username}{u.id === me.id && <span className="muted small"> (you)</span>}</td>
                    <td>{u.full_name}</td>
                    <td>{u.role}</td>
                    <td><StatusBadge value={u.is_active ? 'Active' : 'Inactive'} /></td>
                    <td>{formatDate(u.created_at)}</td>
                    <td className="row-actions"><button className="btn btn-small" onClick={() => setEditing(u)}>Edit</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </TableWrap>
        </div>
      )}
      {editing && (
        <Modal title={editing === 'new' ? 'Add user' : `Edit ${editing.username}`} onClose={() => setEditing(null)}>
          <UserForm initial={editing === 'new' ? null : editing} isSelf={editing !== 'new' && editing.id === me.id}
            onSubmit={save} onCancel={() => setEditing(null)} />
        </Modal>
      )}
    </>
  )
}

function UserForm({ initial, isSelf, onSubmit, onCancel }) {
  const isNew = !initial
  const [f, setF] = useState({
    username: initial?.username || '', full_name: initial?.full_name || '', password: '',
    role: initial?.role || 'Viewer', is_active: initial?.is_active ?? true,
  })
  const [errors, setErrors] = useState({})
  const [saving, setSaving] = useState(false)
  const set = (k) => (e) => setF({ ...f, [k]: e.target.type === 'checkbox' ? e.target.checked : e.target.value })

  async function submit(e) {
    e.preventDefault()
    const errs = {}
    if (isNew && !/^[a-zA-Z0-9._-]{3,40}$/.test(f.username.trim())) errs.username = '3–40 letters, digits, dot, dash or underscore'
    if (!f.full_name.trim()) errs.full_name = 'Name is required'
    if ((isNew || f.password) && f.password.length < 8) errs.password = 'At least 8 characters'
    setErrors(errs)
    if (Object.keys(errs).length) return
    const payload = isNew
      ? { username: f.username.trim(), full_name: f.full_name.trim(), password: f.password, role: f.role }
      : { full_name: f.full_name.trim(), role: f.role, is_active: f.is_active, ...(f.password ? { password: f.password } : {}) }
    setSaving(true)
    try {
      await onSubmit(payload)
    } catch (err) {
      setErrors({ ...err.fieldErrors, form: Object.keys(err.fieldErrors).length ? '' : err.message })
      setSaving(false)
    }
  }

  return (
    <form className="form" onSubmit={submit} noValidate>
      {errors.form && <div className="alert alert-error" role="alert">{errors.form}</div>}
      {isNew && (
        <Field label="Username" name="username" error={errors.username} required hint="Used to sign in; saved in lower case">
          <input id="username" value={f.username} onChange={set('username')} autoComplete="off" />
        </Field>
      )}
      <Field label="Full name" name="full_name" error={errors.full_name} required>
        <input id="full_name" value={f.full_name} onChange={set('full_name')} />
      </Field>
      <Field label={isNew ? 'Password' : 'New password'} name="password" error={errors.password} required={isNew}
        hint={isNew ? 'At least 8 characters' : 'Leave empty to keep the current password'}>
        <input id="password" type="password" value={f.password} onChange={set('password')} autoComplete="new-password" />
      </Field>
      <Field label="Role" name="role" hint={isSelf ? 'You cannot change your own role' : undefined}>
        <select id="role" value={f.role} onChange={set('role')} disabled={isSelf}>
          <option value="Viewer">Viewer (read only)</option>
          <option value="Admin">Admin (full access)</option>
        </select>
      </Field>
      {!isNew && !isSelf && (
        <label className="switch"><input type="checkbox" checked={f.is_active} onChange={set('is_active')} /><span>Can sign in</span></label>
      )}
      <div className="form-actions">
        <button type="button" className="btn" onClick={onCancel} disabled={saving}>Cancel</button>
        <button className="btn btn-primary" disabled={saving}>{saving ? 'Saving…' : isNew ? 'Create user' : 'Save changes'}</button>
      </div>
    </form>
  )
}
