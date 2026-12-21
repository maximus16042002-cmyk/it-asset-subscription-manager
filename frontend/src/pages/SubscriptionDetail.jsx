import { useState } from 'react'
import { useParams } from 'react-router-dom'
import { api } from '../api'
import { useAuth } from '../auth'
import SubscriptionForm from '../components/SubscriptionForm'
import { useToast } from '../components/Toast'
import {
  ConfirmDialog, EmptyState, ErrorBanner, Loading, PageHeader, StatusBadge, TableWrap, UtilizationBar,
} from '../components/ui'
import { daysLabel, formatDate, formatDateTime, formatINR } from '../format'
import { useFetch } from '../hooks/useFetch'

export default function SubscriptionDetail() {
  const { id } = useParams()
  const toast = useToast()
  const { isAdmin } = useAuth()
  const { data: sub, loading, error, reload, setData } = useFetch(`/subscriptions/${id}`)
  const options = useFetch('/meta/options')
  const [editing, setEditing] = useState(false)
  const [confirmRenew, setConfirmRenew] = useState(false)
  const [busy, setBusy] = useState(false)
  const [usedDraft, setUsedDraft] = useState(null) // quick license-usage editor

  if (loading && !sub) return <Loading />
  if (error) return (
    <>
      <PageHeader title="Subscription" back={{ to: '/subscriptions', label: 'Subscriptions' }} />
      <ErrorBanner error={error} onRetry={reload} />
    </>
  )

  // PATCH helper used by the quick actions below.
  async function patch(body, message) {
    setBusy(true)
    try {
      setData(await api.patch(`/subscriptions/${id}`, body))
      toast.success(message)
      return true
    } catch (e) {
      toast.error(e.message)
      return false
    } finally {
      setBusy(false)
    }
  }

  async function saveEdit(payload) {
    setData(await api.patch(`/subscriptions/${id}`, payload))
    setEditing(false)
    toast.success('Subscription saved')
  }

  async function renew() {
    setBusy(true)
    try {
      const res = await api.post(`/subscriptions/${id}/renew`)
      setData(res.subscription)
      toast.success(res.message)
      setConfirmRenew(false)
    } catch (e) {
      toast.error(e.message)
    } finally {
      setBusy(false)
    }
  }

  async function saveUsed(e) {
    e.preventDefault()
    if (String(usedDraft ?? '').trim() === '') return toast.error('Enter the number of used licenses (0 or more)')
    const n = Number(usedDraft)
    if (!Number.isInteger(n) || n < 0) return toast.error('Used licenses must be a whole number, 0 or more')
    if (n > sub.total_licenses) return toast.error(`Used licenses cannot exceed ${sub.total_licenses}`)
    if (await patch({ used_licenses: n }, `License usage updated to ${n}/${sub.total_licenses}`)) setUsedDraft(null)
  }

  const isActive = sub.subscription_status === 'Active'
  const dueSoon = isActive && sub.days_until_renewal >= 0 && sub.days_until_renewal <= 30

  return (
    <>
      <PageHeader
        back={{ to: '/subscriptions', label: 'Subscriptions' }}
        title={<>{sub.subscription_name} <StatusBadge value={sub.subscription_status} /></>}
        subtitle={`${sub.service_provider} · ${sub.subscription_category}`}
        actions={!editing && isAdmin && (
          <>
            <button className="btn" onClick={() => setEditing(true)}>Edit details</button>
            <button className="btn btn-primary" onClick={() => setConfirmRenew(true)} disabled={!isActive || busy}
              title={isActive ? 'Move the renewal date forward by one billing cycle' : 'Only Active subscriptions can be renewed'}>
              Renew
            </button>
          </>
        )}
      />

      {!isActive && (
        <div className="alert alert-info">This subscription is {sub.subscription_status}: it is not counted in recurring
          expenses and cannot be renewed until it is set back to Active.</div>
      )}

      {editing ? (
        <section className="card card-pad">
          <h2 className="section-title">Edit subscription</h2>
          <SubscriptionForm options={options.data} submitLabel="Save changes" onSubmit={saveEdit} onCancel={() => setEditing(false)}
            initial={{ ...sub, subscription_cost: String(sub.subscription_cost), total_licenses: String(sub.total_licenses),
              used_licenses: String(sub.used_licenses), notes: sub.notes || '' }} />
        </section>
      ) : (
        <>
          <div className="metric-row">
            <Metric label={`Cost (${sub.billing_cycle})`} value={formatINR(sub.subscription_cost)} />
            <Metric label="Monthly equivalent" value={formatINR(sub.monthly_equivalent_cost)} />
            <Metric label="Annual equivalent" value={formatINR(sub.annual_equivalent_cost)} />
            <Metric label="Unused license cost / month" value={formatINR(sub.unused_license_monthly_cost)}
              note="Estimated share of cost, not guaranteed savings" warn={sub.unused_license_monthly_cost > 0 && sub.low_utilization} />
          </div>

          <div className="detail-grid">
            <section className="card card-pad">
              <h2 className="section-title">Details</h2>
              <dl className="info-grid">
                <Info label="Service provider" value={sub.service_provider} />
                <Info label="Category" value={sub.subscription_category} />
                <Info label="Billing cycle" value={sub.billing_cycle} />
                <Info label="Start date" value={formatDate(sub.subscription_start_date)} />
                <Info label="Next renewal" value={<>
                  {formatDate(sub.next_renewal_date)}{' '}
                  {isActive && <span className={dueSoon ? 'tag tag-warn' : 'muted small'}>{daysLabel(sub.days_until_renewal)}</span>}
                </>} />
                <Info label="Auto-renewal" value={sub.auto_renewal ? 'Enabled' : 'Disabled'} />
                <Info label="Counted in expenses" value={sub.counts_toward_expenses ? 'Yes' : 'No (not Active)'} />
                <Info label="Last updated" value={formatDateTime(sub.updated_at)} />
              </dl>
              <h3 className="sub-title">Additional notes</h3>
              <p className={sub.notes ? 'notes' : 'muted'}>{sub.notes || 'No notes yet.'}</p>
            </section>

            <aside className="side-stack">
              <section className="card card-pad">
                <h2 className="section-title">Licenses</h2>
                <UtilizationBar pct={sub.license_utilization_pct} low={sub.low_utilization} />
                <p className="muted small">{sub.used_licenses} used · {sub.unused_licenses} unused · {sub.total_licenses} purchased</p>
                {sub.low_utilization && <p className="field-hint warn-text">Below 50% utilisation: consider reducing seats.</p>}
                {!isAdmin ? null : usedDraft === null ? (
                  <button className="btn btn-small" onClick={() => setUsedDraft(String(sub.used_licenses))}>Update usage</button>
                ) : (
                  <form className="inline-form" onSubmit={saveUsed}>
                    <label htmlFor="used" className="sr-only">Used licenses</label>
                    <input id="used" type="number" min="0" max={sub.total_licenses} value={usedDraft}
                      onChange={(e) => setUsedDraft(e.target.value)} autoFocus />
                    <button className="btn btn-small btn-primary" disabled={busy}>Save</button>
                    <button type="button" className="btn btn-small" onClick={() => setUsedDraft(null)}>Cancel</button>
                  </form>
                )}
              </section>

              {isAdmin && <section className="card card-pad">
                <h2 className="section-title">Quick actions</h2>
                <label className="switch">
                  <input type="checkbox" checked={sub.auto_renewal} disabled={busy}
                    onChange={(e) => patch({ auto_renewal: e.target.checked },
                      `Auto-renewal ${e.target.checked ? 'enabled' : 'disabled'}`)} />
                  <span>Auto-renewal</span>
                </label>
                <p className="muted small">Status</p>
                <div className="status-buttons">
                  {['Active', 'Expired', 'Cancelled'].map((s) => (
                    <button key={s} className={`btn btn-small ${sub.subscription_status === s ? 'is-current' : ''}`}
                      disabled={busy || sub.subscription_status === s}
                      onClick={() => patch({ subscription_status: s }, `Status changed to ${s}`)}>{s}</button>
                  ))}
                </div>
              </section>}
            </aside>
          </div>
        </>
      )}

      <section className="card card-pad">
        <h2 className="section-title">Renewal history</h2>
        {sub.renewal_history.length === 0 ? (
          <EmptyState title="Not renewed through the app yet" />
        ) : (
          <TableWrap>
            <table>
              <thead><tr><th>Renewed on</th><th>From</th><th>To</th><th>Cycle</th><th className="num">Cost</th></tr></thead>
              <tbody>
                {sub.renewal_history.map((r) => (
                  <tr key={r.id}>
                    <td>{formatDateTime(r.renewed_at)}</td>
                    <td>{formatDate(r.previous_renewal_date)}</td>
                    <td>{formatDate(r.new_renewal_date)}</td>
                    <td>{r.billing_cycle}</td>
                    <td className="num">{formatINR(r.cost_at_renewal)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </TableWrap>
        )}
      </section>

      {confirmRenew && (
        <ConfirmDialog title="Renew subscription?" confirmLabel="Renew" busy={busy} onConfirm={renew}
          onCancel={() => setConfirmRenew(false)}
          message={`The next renewal date (${formatDate(sub.next_renewal_date)}) will move forward by one ${sub.billing_cycle.toLowerCase()} billing cycle, using calendar months. No payment is made.`} />
      )}
    </>
  )
}

function Info({ label, value }) {
  return <div><dt>{label}</dt><dd>{value}</dd></div>
}

function Metric({ label, value, note, warn }) {
  return (
    <div className={`card metric ${warn ? 'metric-warn' : ''}`}>
      <p className="metric-label">{label}</p>
      <p className="metric-value">{value}</p>
      {note && <p className="muted small">{note}</p>}
    </div>
  )
}
