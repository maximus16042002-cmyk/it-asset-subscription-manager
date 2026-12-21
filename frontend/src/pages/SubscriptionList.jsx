import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { qs } from '../api'
import { useFetch } from '../hooks/useFetch'
import { EmptyState, ErrorBanner, ExportButton, Loading, PageHeader, StatusBadge, TableWrap, UtilizationBar } from '../components/ui'
import { useAuth } from '../auth'
import { daysLabel, formatDate, formatINR } from '../format'

const SORTS = [
  ['next_renewal_date:asc', 'Renewal: soonest'],
  ['subscription_cost:desc', 'Cost: high to low'],
  ['subscription_cost:asc', 'Cost: low to high'],
  ['subscription_name:asc', 'Name A–Z'],
]

export default function SubscriptionList() {
  const navigate = useNavigate()
  const { isAdmin } = useAuth()
  const [params, setParams] = useSearchParams()
  const get = (k, d = '') => params.get(k) || d
  const [search, setSearch] = useState(get('search'))

  // When the URL changes from outside (sidebar link, back button), show its search in the box.
  // A change this page made itself is skipped, so typing is never overwritten.
  const urlSearch = params.get('search') || ''
  const pushed = useRef(urlSearch)
  useEffect(() => {
    if (urlSearch !== pushed.current) { pushed.current = urlSearch; setSearch(urlSearch) }
  }, [urlSearch])

  useEffect(() => {
    if (search === urlSearch) return undefined
    const t = setTimeout(() => { pushed.current = search; update('search', search) }, 300)
    return () => clearTimeout(t)
  }, [search]) // eslint-disable-line react-hooks/exhaustive-deps

  function update(key, value) {
    const next = new URLSearchParams(window.location.search)
    if (value) next.set(key, value); else next.delete(key)
    setParams(next, { replace: true })
  }

  const [sort_by, order] = get('sort', 'next_renewal_date:asc').split(':')
  const query = qs({
    status: get('status'), billing_cycle: get('billing_cycle'), category: get('category'),
    low_utilization: get('low_utilization'), renewing_within_days: get('renewing_within_days'),
    search: get('search'), sort_by, order,
  })
  const list = useFetch('/subscriptions' + query)
  const options = useFetch('/meta/options')
  const items = list.data?.items || []
  const anyFilter = ['status', 'billing_cycle', 'category', 'low_utilization', 'renewing_within_days', 'search']
    .some((k) => params.get(k))
  const activeMonthly = items.filter((s) => s.counts_toward_expenses).reduce((t, s) => t + s.monthly_equivalent_cost, 0)

  return (
    <>
      <PageHeader title="Subscriptions" subtitle="Recurring software, cloud and service costs"
        actions={<>
          <ExportButton path={'/subscriptions/export' + query} />
          {isAdmin && <Link className="btn btn-primary" to="/subscriptions/new">+ Add subscription</Link>}
        </>} />

      <div className="filters card">
        <input type="search" placeholder="Search name or provider" value={search}
          onChange={(e) => setSearch(e.target.value)} aria-label="Search subscriptions" className="grow" />
        <select value={get('status')} onChange={(e) => update('status', e.target.value)} aria-label="Status">
          <option value="">All statuses</option>
          {options.data?.subscription_statuses.map((s) => <option key={s}>{s}</option>)}
        </select>
        <select value={get('billing_cycle')} onChange={(e) => update('billing_cycle', e.target.value)} aria-label="Billing cycle">
          <option value="">All billing cycles</option>
          {options.data?.billing_cycles.map((s) => <option key={s}>{s}</option>)}
        </select>
        <select value={get('category')} onChange={(e) => update('category', e.target.value)} aria-label="Category">
          <option value="">All categories</option>
          {options.data?.subscription_categories.map((s) => <option key={s}>{s}</option>)}
        </select>
        <select value={get('sort', 'next_renewal_date:asc')} onChange={(e) => update('sort', e.target.value)} aria-label="Sort">
          {SORTS.map(([v, l]) => <option key={v} value={v}>Sort: {l}</option>)}
        </select>
        <label className="checkbox inline">
          <input type="checkbox" checked={get('low_utilization') === 'true'}
            onChange={(e) => update('low_utilization', e.target.checked ? 'true' : '')} />
          Under 50% used
        </label>
        {anyFilter && <button className="btn btn-link" onClick={() => { pushed.current = ''; setSearch(''); setParams({}) }}>Clear</button>}
      </div>

      {get('renewing_within_days') && (
        <div className="alert alert-info">Showing subscriptions renewing within {get('renewing_within_days')} days.
          <button className="btn btn-link" onClick={() => update('renewing_within_days', '')}>Show all</button></div>
      )}

      <ErrorBanner error={list.error} onRetry={list.reload} />
      {list.loading && !list.data ? <Loading /> : !list.error && (
        items.length === 0 ? (
          <EmptyState title={anyFilter ? 'No subscriptions match these filters' : 'No subscriptions yet'}
            action={!anyFilter && isAdmin && <Link className="btn btn-primary" to="/subscriptions/new">Add the first subscription</Link>} />
        ) : (
          <div className={`card ${list.loading ? 'is-refreshing' : ''}`}>
            <TableWrap>
              <table className="clickable">
                <thead>
                  <tr><th>Subscription</th><th>Provider</th><th>Category</th><th className="num">Cost</th><th>Billing</th>
                    <th>Next renewal</th><th>License utilization</th><th>Status</th></tr>
                </thead>
                <tbody>
                  {items.map((s) => (
                    <tr key={s.id} onClick={() => navigate(`/subscriptions/${s.id}`)} className={s.low_utilization ? 'row-low' : ''}>
                      <td><Link to={`/subscriptions/${s.id}`} onClick={(e) => e.stopPropagation()}>{s.subscription_name}</Link></td>
                      <td>{s.service_provider}</td>
                      <td>{s.subscription_category}</td>
                      <td className="num">
                        {formatINR(s.subscription_cost)}
                        {s.billing_cycle !== 'Monthly' && <div className="muted small">{formatINR(s.monthly_equivalent_cost)}/mo</div>}
                      </td>
                      <td>{s.billing_cycle}</td>
                      <td>
                        {formatDate(s.next_renewal_date)}
                        {s.subscription_status === 'Active' && s.days_until_renewal >= 0 && s.days_until_renewal <= 30 &&
                          <div className="tag tag-warn">{daysLabel(s.days_until_renewal)}</div>}
                        {s.subscription_status === 'Active' && s.days_until_renewal < 0 &&
                          <div className="tag tag-danger">overdue</div>}
                      </td>
                      <td>
                        <UtilizationBar pct={s.license_utilization_pct} low={s.low_utilization} />
                        <span className="muted small">{s.used_licenses}/{s.total_licenses} used</span>
                      </td>
                      <td><StatusBadge value={s.subscription_status} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </TableWrap>
            <p className="table-foot muted">
              {items.length} subscription{items.length === 1 ? '' : 's'} · Active ones shown cost {formatINR(activeMonthly)}/month.
              Rows highlighted in amber use less than 50% of their licenses.
            </p>
          </div>
        )
      )}
    </>
  )
}
