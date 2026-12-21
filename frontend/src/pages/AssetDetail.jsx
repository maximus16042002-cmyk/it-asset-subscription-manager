import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api } from '../api'
import { useAuth } from '../auth'
import AssetQr from '../components/AssetQr'
import AssetForm from '../components/AssetForm'
import { useToast } from '../components/Toast'
import {
  ConfirmDialog, EmptyState, ErrorBanner, Field, Loading, Modal, PageHeader, StatusBadge, TableWrap,
} from '../components/ui'
import { daysLabel, formatDate, formatDateTime, formatINR } from '../format'
import { useFetch } from '../hooks/useFetch'

export default function AssetDetail() {
  const { id } = useParams()
  const toast = useToast()
  const { isAdmin } = useAuth()
  const { data: asset, loading, error, reload, setData } = useFetch(`/assets/${id}`)
  const options = useFetch('/meta/options')
  const [editing, setEditing] = useState(false)
  const [assigning, setAssigning] = useState(false)
  const [confirmUnassign, setConfirmUnassign] = useState(false)
  const [busy, setBusy] = useState(false)

  if (loading && !asset) return <Loading />
  if (error) return (
    <>
      <PageHeader title="Asset" back={{ to: '/assets', label: 'IT Assets' }} />
      <ErrorBanner error={error} onRetry={reload} />
    </>
  )

  async function saveEdit(payload) {
    const updated = await api.patch(`/assets/${id}`, payload)
    setData(updated)
    setEditing(false)
    toast.success('Asset details saved')
  }

  async function changeStatus(status) {
    setBusy(true)
    try {
      setData(await api.patch(`/assets/${id}`, { asset_status: status }))
      toast.success(`Status changed to ${status}`)
    } catch (e) {
      toast.error(e.message)
    } finally {
      setBusy(false)
    }
  }

  async function unassign() {
    setBusy(true)
    try {
      const name = asset.assigned_employee?.employee_name
      setData(await api.post(`/assets/${id}/unassign`))
      toast.success(`${asset.asset_code} unassigned from ${name}. It is Available again.`)
      setConfirmUnassign(false)
    } catch (e) {
      toast.error(e.message)
    } finally {
      setBusy(false)
    }
  }

  const canAssign = asset.asset_status === 'Available'
  const isAssigned = asset.asset_status === 'Assigned'

  return (
    <>
      <PageHeader
        back={{ to: '/assets', label: 'IT Assets' }}
        title={<>{asset.asset_name} <StatusBadge value={asset.asset_status} /></>}
        subtitle={<span className="mono">{asset.asset_code}</span>}
        actions={!editing && isAdmin && <button className="btn" onClick={() => setEditing(true)}>Edit details</button>}
      />

      <div className="detail-grid">
        <section className="card card-pad">
          {editing ? (
            <>
              <h2 className="section-title">Edit asset</h2>
              <AssetForm mode="edit" options={options.data}
                initial={{ ...asset, purchase_price: String(asset.purchase_price), notes: asset.notes || '' }}
                onSubmit={saveEdit} onCancel={() => setEditing(false)} submitLabel="Save changes" />
            </>
          ) : (
            <>
              <h2 className="section-title">Details</h2>
              <dl className="info-grid">
                <Info label="Asset ID" value={<span className="mono">{asset.asset_code}</span>} />
                <Info label="Category" value={asset.asset_category} />
                <Info label="Brand" value={asset.brand} />
                <Info label="Model" value={asset.model} />
                <Info label="Serial number" value={<span className="mono">{asset.serial_number}</span>} />
                <Info label="Purchase price" value={formatINR(asset.purchase_price)} />
                <Info label="Purchase date" value={formatDate(asset.purchase_date)} />
                <Info label="Warranty expiry" value={
                  <>
                    {formatDate(asset.warranty_expiry_date)}{' '}
                    <span className={asset.warranty_expiring_soon ? 'tag tag-warn' : 'muted small'}>
                      {asset.warranty_days_left < 0 ? 'expired' : daysLabel(asset.warranty_days_left)}
                    </span>
                  </>
                } />
                <Info label="Last updated" value={formatDateTime(asset.updated_at)} />
              </dl>
              <h3 className="sub-title">Additional notes</h3>
              <p className={asset.notes ? 'notes' : 'muted'}>{asset.notes || (isAdmin ? 'No notes yet. Use Edit details to add some.' : 'No notes yet.')}</p>
            </>
          )}
        </section>

        <aside className="side-stack">
          <section className="card card-pad">
            <h2 className="section-title">Assignment</h2>
            {isAssigned ? (
              <>
                <p className="holder">
                  <span className="avatar" aria-hidden="true">{asset.assigned_employee.employee_name[0]}</span>
                  <span>
                    <strong>{asset.assigned_employee.employee_name}</strong><br />
                    <span className="muted small">{asset.assigned_employee.employee_id} · {asset.assigned_employee.department}</span>
                  </span>
                </p>
                {isAdmin && <button className="btn btn-block" onClick={() => setConfirmUnassign(true)} disabled={busy}>Unassign</button>}
              </>
            ) : (
              <>
                <p className="muted">Not assigned to anyone.</p>
                {isAdmin && <button className="btn btn-primary btn-block" onClick={() => setAssigning(true)} disabled={!canAssign || busy}>
                  Assign to employee
                </button>}
                {isAdmin && !canAssign && <p className="field-hint">Only Available assets can be assigned. This one is {asset.asset_status}.</p>}
              </>
            )}
          </section>

          {isAdmin && <section className="card card-pad">
            <h2 className="section-title">Change status</h2>
            {isAssigned ? (
              <p className="muted small">Unassign the asset first to send it for maintenance or retire it.</p>
            ) : (
              <div className="status-buttons">
                {['Available', 'Under Maintenance', 'Retired'].map((s) => (
                  <button key={s} className={`btn btn-small ${asset.asset_status === s ? 'is-current' : ''}`}
                    disabled={busy || asset.asset_status === s} onClick={() => changeStatus(s)}>{s}</button>
                ))}
              </div>
            )}
          </section>}
          <AssetQr asset={asset} />
        </aside>
      </div>

      <section className="card card-pad">
        <h2 className="section-title">Assignment history</h2>
        {asset.assignment_history.length === 0 ? (
          <EmptyState title="Never assigned" />
        ) : (
          <TableWrap>
            <table>
              <thead><tr><th>Employee</th><th>Assigned on</th><th>Returned on</th></tr></thead>
              <tbody>
                {asset.assignment_history.map((h) => (
                  <tr key={h.id}>
                    <td>{h.employee.employee_name} <span className="muted small">({h.employee.employee_id})</span></td>
                    <td>{formatDateTime(h.assigned_at)}</td>
                    <td>{h.unassigned_at ? formatDateTime(h.unassigned_at) : <span className="badge badge-blue">Current</span>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </TableWrap>
        )}
      </section>

      {assigning && (
        <AssignDialog asset={asset} onClose={() => setAssigning(false)} onDone={(updated) => {
          setData(updated)
          setAssigning(false)
          toast.success(`${updated.asset_code} assigned to ${updated.assigned_employee.employee_name}`)
        }} />
      )}
      {confirmUnassign && (
        <ConfirmDialog title="Unassign asset?" busy={busy} confirmLabel="Unassign"
          message={`${asset.asset_code} will be taken back from ${asset.assigned_employee.employee_name} and marked Available.`}
          onConfirm={unassign} onCancel={() => setConfirmUnassign(false)} />
      )}
    </>
  )
}

function Info({ label, value }) {
  return <div><dt>{label}</dt><dd>{value}</dd></div>
}

function AssignDialog({ asset, onClose, onDone }) {
  const { data, loading, error } = useFetch('/employees?status=Active')
  const [employeeId, setEmployeeId] = useState('')
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(e) {
    e.preventDefault()
    if (!employeeId) { setErr('Choose an employee'); return }
    setBusy(true)
    try {
      onDone(await api.post(`/assets/${asset.id}/assign`, { employee_id: Number(employeeId) }))
    } catch (e2) {
      setErr(e2.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <Modal title={`Assign ${asset.asset_code}`} onClose={onClose} width={460}>
      <ErrorBanner error={error} />
      {loading ? <Loading /> : (
        <form className="form" onSubmit={submit}>
          <Field label="Employee" name="employee" error={err} hint="Only active employees can receive assets">
            <select id="employee" value={employeeId} onChange={(e) => { setEmployeeId(e.target.value); setErr('') }} autoFocus>
              <option value="">Select an employee</option>
              {data?.items.map((e) => (
                <option key={e.id} value={e.id}>{e.employee_name} ({e.employee_id}) · {e.department}</option>
              ))}
            </select>
          </Field>
          <p className="muted small">The status will change to <strong>Assigned</strong>. <Link to="/employees">Manage employees</Link></p>
          <div className="form-actions">
            <button type="button" className="btn" onClick={onClose} disabled={busy}>Cancel</button>
            <button className="btn btn-primary" disabled={busy}>{busy ? 'Assigning…' : 'Assign'}</button>
          </div>
        </form>
      )}
    </Modal>
  )
}
