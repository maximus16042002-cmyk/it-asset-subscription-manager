import { Link } from 'react-router-dom'
import {
  Bar, BarChart, CartesianGrid, Cell, LabelList, Pie, PieChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import { useFetch } from '../hooks/useFetch'
import { EmptyState, ErrorBanner, Loading, PageHeader, StatusBadge, TableWrap } from '../components/ui'
import { daysLabel, formatDate, formatINR, formatINRShort, formatINRWhole } from '../format'

// Chart colours (validated colour-blind-safe categorical order) and chart ink.
const C = {
  blue: '#257de0', orange: '#f47230', aqua: '#00b894', yellow: '#f2a600',
  grid: '#e6e8ec', axis: '#6b7280',
}
const STATUS_COLORS = { Available: C.aqua, Assigned: C.blue, 'Under Maintenance': C.yellow, Retired: '#9aa1ab' }

export default function Dashboard() {
  // Each section loads independently, straight from the API (nothing hard-coded).
  const summary = useFetch('/dashboard/summary')
  const expenses = useFetch('/dashboard/expenses')
  const renewals = useFetch('/dashboard/upcoming-renewals?days=30')
  const warranty = useFetch('/dashboard/warranty-expiring?days=30')
  const distribution = useFetch('/dashboard/asset-distribution')
  const utilization = useFetch('/dashboard/license-utilization')

  const s = summary.data

  return (
    <>
      <PageHeader title="Technology Dashboard"
        subtitle={s ? `Live figures as of ${formatDate(s.as_of_date)} (IST). Expenses include Active subscriptions only.` : 'Live figures'} />

      <ErrorBanner error={summary.error} onRetry={summary.reload} />
      {summary.loading && !s ? <Loading label="Loading summary…" /> : s && (
        <>
          <h2 className="group-title">IT assets</h2>
          <div className="stat-grid">
            <Stat label="Total IT assets" value={s.total_assets} to="/assets" />
            <Stat label="Assigned" value={s.assigned_assets} to="/assets?status=Assigned" />
            <Stat label="Available" value={s.available_assets} to="/assets?status=Available" />
            <Stat label="Under maintenance" value={s.under_maintenance_assets} to="/assets?status=Under%20Maintenance" />
            <Stat label="Total purchase value" value={formatINRWhole(s.total_asset_purchase_value)} note="All assets, incl. retired" />
            <Stat label="Warranty ending ≤ 30 days" value={s.warranties_expiring_30_days} warn={s.warranties_expiring_30_days > 0}
              note="Non-retired assets" href="#warranty" />
          </div>

          <h2 className="group-title">Software subscriptions</h2>
          <div className="stat-grid">
            <Stat label="Active subscriptions" value={s.active_subscriptions} to="/subscriptions?status=Active" />
            <Stat label="Monthly expense (est.)" value={formatINR(s.monthly_subscription_expense)} accent />
            <Stat label="Annual expense (est.)" value={formatINR(s.annual_subscription_expense)} accent />
            <Stat label="Renewing ≤ 30 days" value={s.subscriptions_renewing_30_days} warn={s.subscriptions_renewing_30_days > 0}
              href="#renewals" />
            <Stat label="Unused licenses" value={s.total_unused_licenses}
              note={`${s.low_utilization_subscriptions} subscription(s) under 50% used`}
              to="/subscriptions?status=Active&low_utilization=true" />
            <Stat label="Unused license cost / month" value={formatINR(s.monthly_unused_license_cost)}
              note="Estimated allocation, not actual savings" />
          </div>
        </>
      )}

      <div className="chart-grid">
        <ChartCard title="Monthly expense by category" subtitle="Monthly equivalent of Active subscriptions"
          state={expenses} isEmpty={(d) => d.by_category.length === 0}>
          {(d) => (
            <ResponsiveContainer width="100%" height={Math.max(180, d.by_category.length * 38)}>
              <BarChart data={d.by_category} layout="vertical" margin={{ left: 8, right: 64, top: 4, bottom: 4 }}>
                <CartesianGrid horizontal={false} stroke={C.grid} />
                <XAxis type="number" tickFormatter={formatINRShort} stroke={C.axis} fontSize={12} />
                <YAxis type="category" dataKey="category" width={150} stroke={C.axis} fontSize={12} tickLine={false} />
                <Tooltip formatter={(v) => [formatINR(v), 'Per month']} cursor={{ fill: 'rgba(37,125,224,0.06)' }} />
                <Bar isAnimationActive={false} dataKey="monthly_equivalent" fill={C.blue} radius={[0, 4, 4, 0]} barSize={18}>
                  <LabelList dataKey="monthly_equivalent" position="right" formatter={formatINRShort} fontSize={12} fill="#374151" />
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          )}
        </ChartCard>

        <ChartCard title="IT assets by status" state={distribution} isEmpty={(d) => d.by_status.every((x) => x.count === 0)}>
          {(d) => (
            <div className="donut-wrap">
              <ResponsiveContainer width="100%" height={220}>
                <PieChart>
                  <Pie isAnimationActive={false} data={d.by_status.filter((x) => x.count > 0)} dataKey="count" nameKey="status"
                    innerRadius={58} outerRadius={90} paddingAngle={2} stroke="#fff" strokeWidth={2}>
                    {d.by_status.filter((x) => x.count > 0).map((x) => <Cell key={x.status} fill={STATUS_COLORS[x.status]} />)}
                  </Pie>
                  <Tooltip formatter={(v, n) => [`${v} asset${v === 1 ? '' : 's'}`, n]} />
                </PieChart>
              </ResponsiveContainer>
              <ul className="legend">
                {d.by_status.map((x) => (
                  <li key={x.status}>
                    <span className="swatch" style={{ background: STATUS_COLORS[x.status] }} />
                    <Link to={`/assets?status=${encodeURIComponent(x.status)}`}>{x.status}</Link>
                    <strong>{x.count}</strong>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </ChartCard>

        <ChartCard title="License utilization" subtitle="Active subscriptions · dashed line = 50%. Orange = under 50%"
          state={utilization} isEmpty={(d) => d.items.length === 0}>
          {(d) => (
            <ResponsiveContainer width="100%" height={Math.max(180, d.items.length * 34)}>
              <BarChart data={d.items} layout="vertical" margin={{ left: 8, right: 48, top: 4, bottom: 4 }}>
                <CartesianGrid horizontal={false} stroke={C.grid} />
                <XAxis type="number" domain={[0, 100]} tickFormatter={(v) => `${v}%`} stroke={C.axis} fontSize={12} />
                <YAxis type="category" dataKey="subscription_name" width={170} stroke={C.axis} fontSize={12} tickLine={false}
                  tickFormatter={(n) => (n.length > 24 ? n.slice(0, 23) + '…' : n)} />
                <Tooltip formatter={(v, _n, p) => [`${v}% (${p.payload.used_licenses}/${p.payload.total_licenses} licenses)`, 'Utilization']}
                  cursor={{ fill: 'rgba(37,125,224,0.06)' }} />
                <ReferenceLine x={50} stroke={C.axis} strokeDasharray="4 4" />
                <Bar isAnimationActive={false} dataKey="license_utilization_pct" radius={[0, 4, 4, 0]} barSize={16}>
                  {d.items.map((x) => <Cell key={x.id} fill={x.low_utilization ? C.orange : C.blue} />)}
                  <LabelList dataKey="license_utilization_pct" position="right" formatter={(v) => `${v}%`} fontSize={12} fill="#374151" />
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          )}
        </ChartCard>

        <ChartCard title="IT assets by category" state={distribution} isEmpty={(d) => d.by_category.every((x) => x.count === 0)}>
          {(d) => (
            <ResponsiveContainer width="100%" height={240}>
              <BarChart data={d.by_category} margin={{ left: -16, right: 8, top: 16, bottom: 4 }}>
                <CartesianGrid vertical={false} stroke={C.grid} />
                <XAxis dataKey="category" stroke={C.axis} fontSize={11} interval={0} tickLine={false}
                  angle={-35} textAnchor="end" height={56}
                  tickFormatter={(c) => c.replace(' Equipment', '').replace('Mobile ', '')} />
                <YAxis allowDecimals={false} stroke={C.axis} fontSize={12} />
                <Tooltip formatter={(v, _n, p) => [`${v} asset(s) · ${formatINR(p.payload.purchase_value)}`, 'Count']}
                  cursor={{ fill: 'rgba(37,125,224,0.06)' }} />
                <Bar isAnimationActive={false} dataKey="count" fill={C.blue} radius={[4, 4, 0, 0]} barSize={28}>
                  <LabelList dataKey="count" position="top" fontSize={12} fill="#374151" />
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          )}
        </ChartCard>
      </div>

      <div className="two-col">
        <section className="card card-pad" id="renewals">
          <div className="section-head">
            <h2 className="section-title">Upcoming renewals <span className="muted small">next 30 days</span></h2>
            <Link to="/subscriptions?status=Active&renewing_within_days=30" className="small">View in list →</Link>
          </div>
          <ErrorBanner error={renewals.error} onRetry={renewals.reload} />
          {renewals.loading && !renewals.data ? <Loading /> : renewals.data && (
            renewals.data.items.length === 0 ? <EmptyState title="No Active subscription renews in the next 30 days" /> : (
              <TableWrap>
                <table>
                  <thead><tr><th>Subscription</th><th>Renews</th><th className="num">Cost</th><th>Auto</th></tr></thead>
                  <tbody>
                    {renewals.data.items.map((r) => (
                      <tr key={r.id}>
                        <td><Link to={`/subscriptions/${r.id}`}>{r.subscription_name}</Link>
                          <div className="muted small">{r.service_provider} · {r.billing_cycle}</div></td>
                        <td>{formatDate(r.next_renewal_date)}<div className={`small ${r.days_until_renewal <= 7 ? 'warn-text' : 'muted'}`}>{daysLabel(r.days_until_renewal)}</div></td>
                        <td className="num">{formatINR(r.subscription_cost)}</td>
                        <td>{r.auto_renewal ? 'Yes' : 'No'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </TableWrap>
            )
          )}
        </section>

        <section className="card card-pad" id="warranty">
          <div className="section-head">
            <h2 className="section-title">Warranty expiring <span className="muted small">next 30 days, non-retired</span></h2>
            <Link to="/assets?sort=warranty_expiry_date:asc" className="small">View in list →</Link>
          </div>
          <ErrorBanner error={warranty.error} onRetry={warranty.reload} />
          {warranty.loading && !warranty.data ? <Loading /> : warranty.data && (
            warranty.data.items.length === 0 ? <EmptyState title="No warranties end in the next 30 days" /> : (
              <TableWrap>
                <table>
                  <thead><tr><th>Asset</th><th>Expires</th><th>Holder</th><th>Status</th></tr></thead>
                  <tbody>
                    {warranty.data.items.map((a) => (
                      <tr key={a.id}>
                        <td><Link to={`/assets/${a.id}`}>{a.asset_name}</Link><div className="muted small mono">{a.asset_code}</div></td>
                        <td>{formatDate(a.warranty_expiry_date)}<div className={`small ${a.warranty_days_left <= 7 ? 'warn-text' : 'muted'}`}>{daysLabel(a.warranty_days_left)}</div></td>
                        <td>{a.assigned_employee?.employee_name || <span className="muted">—</span>}</td>
                        <td><StatusBadge value={a.asset_status} /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </TableWrap>
            )
          )}
        </section>
      </div>
    </>
  )
}

function Stat({ label, value, note, to, href, warn, accent }) {
  const body = (
    <>
      <p className="stat-label">{label}</p>
      <p className="stat-value">{value}</p>
      {note && <p className="stat-note">{note}</p>}
    </>
  )
  const cls = `card stat ${warn ? 'stat-warn' : ''} ${accent ? 'stat-accent' : ''}`
  if (to) return <Link to={to} className={`${cls} stat-link`}>{body}</Link>
  if (href) return <a href={href} className={`${cls} stat-link`}>{body}</a>
  return <div className={cls}>{body}</div>
}

// Card wrapper that handles loading / error / empty for a chart.
function ChartCard({ title, subtitle, state, isEmpty, children }) {
  return (
    <section className="card card-pad chart-card">
      <h2 className="section-title">{title}</h2>
      {subtitle && <p className="muted small chart-sub">{subtitle}</p>}
      <ErrorBanner error={state.error} onRetry={state.reload} />
      {state.loading && !state.data ? <Loading /> : state.data && (isEmpty(state.data) ? <EmptyState title="No data yet" /> : children(state.data))}
    </section>
  )
}
