// Display helpers. Money is INR with Indian digit grouping (1,20,000).
const inr = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 2 })
const inrWhole = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 0 })

export const formatINR = (n) => (n === null || n === undefined ? '—' : inr.format(n))
export const formatINRWhole = (n) => (n === null || n === undefined ? '—' : inrWhole.format(n))

// Short axis labels: ₹1.2L, ₹45K
export function formatINRShort(n) {
  if (n >= 1e7) return `₹${(n / 1e7).toFixed(1)}Cr`
  if (n >= 1e5) return `₹${(n / 1e5).toFixed(1)}L`
  if (n >= 1e3) return `₹${Math.round(n / 1e3)}K`
  return `₹${n}`
}

// The API sends plain dates as "YYYY-MM-DD". Parse them as calendar dates
// (not UTC midnight) so the day never shifts.
export function formatDate(iso) {
  if (!iso) return '—'
  const [y, m, d] = iso.slice(0, 10).split('-').map(Number)
  return new Date(y, m - 1, d).toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' })
}

export function formatDateTime(iso) {
  if (!iso) return '—'
  return new Date(iso).toLocaleString('en-IN', {
    day: '2-digit', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit', timeZone: 'Asia/Kolkata',
  })
}

export function daysLabel(days) {
  if (days === 0) return 'today'
  if (days === 1) return 'tomorrow'
  if (days < 0) return `${-days} days ago`
  return `in ${days} days`
}

// Today's date in IST as YYYY-MM-DD (used for form defaults / max dates).
export function todayIST() {
  return new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Kolkata' }).format(new Date())
}
