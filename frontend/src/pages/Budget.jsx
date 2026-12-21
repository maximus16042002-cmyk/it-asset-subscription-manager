import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Bar, BarChart, CartesianGrid, Legend, Line, ComposedChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api } from '../api'
import { useAuth } from '../auth'
import { useToast } from '../components/Toast'
import { EmptyState, ErrorBanner, Field, Loading, Modal, PageHeader } from '../components/ui'
import { formatINR, formatINRShort, todayIST } from '../format'
import { useFetch } from '../hooks/useFetch'

const STATUS_TONE = { 'Under budget': 'green', 'Near limit': 'amber', 'Over budget': 'red', 'No budget set': 'gray' }
const SEVERITY = { high: ['red', 'High'], medium: ['amber', 'Medium'], low: ['gray', 'Low'] }

const monthLabel = (key) => {
  const [y, m] = key.split('-').map(Number)
  return new Date(y, m - 1, 1).toLocaleDateString('en-IN', { month: 'short', year: 'numeric' })
}

export default function Budget() {
  const { isAdmin } = useAuth()
  const toast = useToast()
  const [month, setMonth] = useState(todayIST().slice(0, 7))
  const report = useFetch(`/budget?month=${month}`)
  const recs = useFetch('/dashboard/recommendations')
  const [editing, setEditing] = useState(false)
  const b = report.data

  async function save(amount, notes) {
    await api.put(`/budget/${month}`, { amount, notes: notes || null })
    setEditing(false)
    report.reload()
    toast.success(`Budget for ${monthLabel(month)} saved`)
  }

  const pct = b?.used_pct ?? 0
  return (
    <>
      <PageHeader title="Budget & Savings" subtitle="Monthly technology budget against what we spend, plus ways to cut costs"
        actions={
          <>
            <label htmlFor="month" className="sr-only">Month</label>
            <input id="month" type="month" value={month} onChange={(e) => e.target.value && setMonth(e.target.value)} />
            {isAdmin && <button className="btn btn-primary" onClick={() => setEditing(true)}>
              {b?.budget != null ? 'Change budget' : 'Set budget'}</button>}
          </>
        } />

      <ErrorBanner error={report.error} onRetry={report.reload} />
      {report.loading && !b ? <Loading /> : b && (
        <>
          <div className="metric-row">
            <Metric label={`Budget · ${monthLabel(b.month)}`} value={b.budget != null ? formatINR(b.budget) : 'Not set'}
              note={b.budget_notes} />
            <Metric label="Spend this month" value={formatINR(b.total_spend)}
              note={`${formatINR(b.subscription_spend)} subscriptions + ${formatINR(b.asset_purchases)} assets (${b.asset_purchase_count})`} />
            <Metric label={b.remaining != null && b.remaining < 0 ? 'Over by' : 'Remaining'}
              value={b.remaining != null ? formatINR(Math.abs(b.remaining)) : '—'} warn={b.remaining != null && b.remaining < 0} />
            <Metric label="Status" value={<span className={`badge badge-${STATUS_TONE[b.status]}`}>{b.status}</span>}
              note={b.used_pct != null ? `${b.used_pct.toFixed(1)}% of budget used` : 'Set a budget to track this month'} />
          </div>

          {b.budget != null && (
            <section className="card card-pad">
              <div className="budget-bar" role="meter" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(pct)}
                aria-label="Budget used">
                <div className={`budget-fill ${pct > 100 ? 'over' : pct >= 90 ? 'near' : ''}`} style={{ width: `${Math.min(pct, 100)}%` }} />
              </div>
              <p className="muted small">{b.basis_note}</p>
            </section>
          )}

          <div className="chart-grid">
            <section className="card card-pad chart-card">
              <h2 className="section-title">Last 6 months</h2>
              <p className="muted small chart-sub">Bars: spend · Line: budget</p>
              <ResponsiveContainer width="100%" height={240}>
                <ComposedChart data={b.history.map((h) => ({ ...h, label: monthLabel(h.month) }))} margin={{ left: 8, right: 8, top: 8 }}>
                  <CartesianGrid vertical={false} stroke="#e6e8ec" />
                  <XAxis dataKey="label" fontSize={12} stroke="#6b7280" />
                  <YAxis tickFormatter={formatINRShort} fontSize={12} stroke="#6b7280" width={60} />
                  <Tooltip formatter={(v, n) => [formatINR(v), n]} />
                  <Legend wrapperStyle={{ fontSize: 12 }} />
                  <Bar isAnimationActive={false} dataKey="subscription_spend" name="Subscriptions" stackId="s" fill="#257de0" />
                  <Bar isAnimationActive={false} dataKey="asset_purchases" name="Asset purchases" stackId="s" fill="#f2a600" />
                  <Line isAnimationActive={false} dataKey="budget" name="Budget" stroke="#b42318" strokeWidth={2} connectNulls={false} />
                </ComposedChart>
              </ResponsiveContainer>
            </section>

            <section className="card card-pad chart-card">
              <h2 className="section-title">Where the money goes</h2>
              <p className="muted small chart-sub">{monthLabel(b.month)}</p>
              {b.spend_by_category.length === 0 ? <EmptyState title="No spend this month" /> : (
                <ResponsiveContainer width="100%" height={Math.max(180, b.spend_by_category.length * 36)}>
                  <BarChart data={b.spend_by_category} layout="vertical" margin={{ left: 8, right: 24 }}>
                    <CartesianGrid horizontal={false} stroke="#e6e8ec" />
                    <XAxis type="number" tickFormatter={formatINRShort} fontSize={12} stroke="#6b7280" />
                    <YAxis type="category" dataKey="category" width={150} fontSize={12} stroke="#6b7280" tickLine={false} />
                    <Tooltip formatter={(v) => [formatINR(v), 'This month']} />
                    <Bar isAnimationActive={false} dataKey="amount" fill="#257de0" radius={[0, 4, 4, 0]} barSize={18} />
                  </BarChart>
                </ResponsiveContainer>
              )}
            </section>
          </div>
        </>
      )}

      <section className="card card-pad" aria-labelledby="recs-title">
        <h2 className="section-title" id="recs-title">Cost-saving suggestions</h2>
        <ErrorBanner error={recs.error} onRetry={recs.reload} />
        {recs.loading && !recs.data ? <Loading /> : recs.data && (
          recs.data.count === 0 ? <EmptyState title="Nothing to suggest right now" hint="All active subscriptions look well used." /> : (
            <>
              <p className="muted">
                Acting on these could save about <strong>{formatINR(recs.data.total_estimated_monthly_saving)}</strong> a month
                ({formatINR(recs.data.total_estimated_annual_saving)} a year). Savings are only shown where our own data supports them.
              </p>
              <ul className="rec-list">
                {recs.data.items.map((r, i) => (
                  <li key={i} className="rec">
                    <span className={`badge badge-${SEVERITY[r.severity][0]}`}>{SEVERITY[r.severity][1]}</span>
                    <span className="rec-title">
                      {r.subscription_ids.length === 1
                        ? <Link to={`/subscriptions/${r.subscription_ids[0]}`}>{r.title}</Link> : r.title}
                    </span>
                    <span className="rec-saving">{r.estimated_monthly_saving != null ? `${formatINR(r.estimated_monthly_saving)}/mo` : ''}</span>
                    <span className="muted small">{r.detail}</span>
                  </li>
                ))}
              </ul>
            </>
          )
        )}
      </section>

      {editing && (
        <Modal title={`Budget for ${monthLabel(month)}`} onClose={() => setEditing(false)} width={420}>
          <BudgetForm initial={b} onSubmit={save} onCancel={() => setEditing(false)} />
        </Modal>
      )}
    </>
  )
}

function BudgetForm({ initial, onSubmit, onCancel }) {
  const [amount, setAmount] = useState(initial?.budget != null ? String(initial.budget) : '')
  const [notes, setNotes] = useState(initial?.budget_notes || '')
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)

  async function submit(e) {
    e.preventDefault()
    const n = Number(amount)
    if (!amount.trim() || !Number.isFinite(n) || n <= 0) { setError('Enter an amount greater than 0'); return }
    if (!/^\d+(\.\d{1,2})?$/.test(amount.trim())) { setError('Use at most 2 decimal places'); return }
    setSaving(true)
    try {
      await onSubmit(n, notes.trim())
    } catch (err) {
      setError(err.fieldErrors?.amount || err.message)
      setSaving(false)
    }
  }

  return (
    <form className="form" onSubmit={submit} noValidate>
      <Field label="Budget amount (INR)" name="amount" error={error} required>
        <input id="amount" inputMode="decimal" value={amount} onChange={(e) => setAmount(e.target.value)} autoFocus
          aria-invalid={Boolean(error)} aria-describedby={error ? 'amount-error' : undefined} />
      </Field>
      <Field label="Notes" name="notes" hint="Optional, e.g. what this month's budget covers">
        <textarea id="notes" rows={2} value={notes} onChange={(e) => setNotes(e.target.value)} maxLength={2000} />
      </Field>
      <div className="form-actions">
        <button type="button" className="btn" onClick={onCancel} disabled={saving}>Cancel</button>
        <button className="btn btn-primary" disabled={saving}>{saving ? 'Saving…' : 'Save budget'}</button>
      </div>
    </form>
  )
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
