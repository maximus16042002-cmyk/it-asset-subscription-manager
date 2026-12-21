import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { qs } from '../api'
import { useAuth } from '../auth'
import { useFetch } from '../hooks/useFetch'
import { EmptyState, ErrorBanner, ExportButton, Loading, PageHeader, StatusBadge, TableWrap } from '../components/ui'
import { formatDate, formatINR } from '../format'

const SORTS = [
  ['asset_code:asc', 'Asset ID'],
  ['purchase_price:desc', 'Price: high to low'],
  ['purchase_price:asc', 'Price: low to high'],
  ['purchase_date:desc', 'Purchase date: newest'],
  ['purchase_date:asc', 'Purchase date: oldest'],
  ['warranty_expiry_date:asc', 'Warranty: ending soonest'],
]

export default function AssetList() {
  const navigate = useNavigate()
  const { isAdmin } = useAuth()
  // Filters live in the URL (?status=Available...) so links from the dashboard
  // and the browser back button keep them.
  const [params, setParams] = useSearchParams()
  const filters = {
    category: params.get('category') || '',
    status: params.get('status') || '',
    assigned_employee_id: params.get('assigned_employee_id') || '',
    sort: params.get('sort') || 'asset_code:asc',
  }
  const [search, setSearch] = useState(params.get('search') || '')

  // When the URL changes from outside (sidebar link, back button), show its search in the box.
  // A change this page made itself is skipped, so typing is never overwritten.
  const urlSearch = params.get('search') || ''
  const pushed = useRef(urlSearch)
  useEffect(() => {
    if (urlSearch !== pushed.current) { pushed.current = urlSearch; setSearch(urlSearch) }
  }, [urlSearch])

  // Wait until the user stops typing for 300 ms before searching.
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

  const [sort_by, order] = filters.sort.split(':')
  const query = qs({
    category: filters.category, status: filters.status, assigned_employee_id: filters.assigned_employee_id,
    search: params.get('search') || '', sort_by, order,
  })
  const list = useFetch('/assets' + query)
  const options = useFetch('/meta/options')
  const employees = useFetch('/employees')

  const items = list.data?.items || []
  const anyFilter = filters.category || filters.status || filters.assigned_employee_id || params.get('search')
  const total = items.reduce((s, a) => s + a.purchase_price, 0)

  return (
    <>
      <PageHeader title="IT Assets" subtitle="Company-owned hardware and who has it"
        actions={<>
          <ExportButton path={'/assets/export' + query} />
          {isAdmin && <Link className="btn btn-primary" to="/assets/new">+ Register asset</Link>}
        </>} />

      <div className="filters card">
        <input type="search" placeholder="Search name, asset ID or serial number" value={search}
          onChange={(e) => setSearch(e.target.value)} aria-label="Search assets" className="grow" />
        <select value={filters.category} onChange={(e) => update('category', e.target.value)} aria-label="Category">
          <option value="">All categories</option>
          {options.data?.asset_categories.map((c) => <option key={c}>{c}</option>)}
        </select>
        <select value={filters.status} onChange={(e) => update('status', e.target.value)} aria-label="Status">
          <option value="">All statuses</option>
          {options.data?.asset_statuses.map((s) => <option key={s}>{s}</option>)}
        </select>
        <select value={filters.assigned_employee_id} onChange={(e) => update('assigned_employee_id', e.target.value)}
          aria-label="Assigned employee">
          <option value="">Any employee</option>
          {employees.data?.items.map((e) => <option key={e.id} value={e.id}>{e.employee_name}</option>)}
        </select>
        <select value={filters.sort} onChange={(e) => update('sort', e.target.value)} aria-label="Sort">
          {SORTS.map(([v, l]) => <option key={v} value={v}>Sort: {l}</option>)}
        </select>
        {anyFilter && <button className="btn btn-link" onClick={() => { pushed.current = ''; setSearch(''); setParams({}) }}>Clear</button>}
      </div>

      <ErrorBanner error={list.error} onRetry={list.reload} />
      {list.loading && !list.data ? <Loading /> : !list.error && (
        items.length === 0 ? (
          <EmptyState title={anyFilter ? 'No assets match these filters' : 'No assets registered yet'}
            hint={anyFilter ? 'Try a different search or clear the filters.' : undefined}
            action={!anyFilter && isAdmin && <Link className="btn btn-primary" to="/assets/new">Register the first asset</Link>} />
        ) : (
          <div className={`card ${list.loading ? 'is-refreshing' : ''}`}>
            <TableWrap>
              <table className="clickable">
                <thead>
                  <tr><th>Asset ID</th><th>Name</th><th>Category</th><th>Brand</th><th className="num">Purchase price</th>
                    <th>Assigned to</th><th>Warranty expiry</th><th>Status</th></tr>
                </thead>
                <tbody>
                  {items.map((a) => (
                    <tr key={a.id} onClick={() => navigate(`/assets/${a.id}`)}>
                      <td className="mono"><Link to={`/assets/${a.id}`} onClick={(e) => e.stopPropagation()}>{a.asset_code}</Link></td>
                      <td>{a.asset_name}</td>
                      <td>{a.asset_category}</td>
                      <td>{a.brand}</td>
                      <td className="num">{formatINR(a.purchase_price)}</td>
                      <td>{a.assigned_employee ? a.assigned_employee.employee_name : <span className="muted">—</span>}</td>
                      <td>
                        {formatDate(a.warranty_expiry_date)}
                        {a.warranty_expiring_soon && <span className="tag tag-warn">{a.warranty_days_left}d left</span>}
                        {a.warranty_days_left < 0 && <span className="tag">expired</span>}
                      </td>
                      <td><StatusBadge value={a.asset_status} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </TableWrap>
            <p className="table-foot muted">{items.length} asset{items.length === 1 ? '' : 's'} · total purchase value {formatINR(total)}</p>
          </div>
        )
      )}
    </>
  )
}
