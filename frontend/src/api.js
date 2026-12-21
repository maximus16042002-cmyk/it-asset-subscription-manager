// Every call to the backend goes through this file.
// The base URL comes from VITE_API_URL (see .env.example).
// A bare host name (e.g. itam-api.onrender.com) is treated as https://.
const RAW_URL = (import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000').replace(/\/$/, '')
const BASE_URL = RAW_URL.includes('://') ? RAW_URL : `https://${RAW_URL}`

// Thrown for any non-2xx response. `fieldErrors` maps field name -> message,
// so forms can show the server's message next to the right input.
export class ApiError extends Error {
  constructor(status, body) {
    const err = body?.error
    super(err?.message || `Request failed (${status})`)
    this.status = status
    this.code = err?.code
    this.fieldErrors = Object.fromEntries((err?.details || []).map((d) => [d.field, d.message]))
  }
}

// ---- login token -------------------------------------------------------
// Kept in localStorage so a page refresh keeps you signed in. The token only
// carries the user id and expiry; the server re-checks the user's role on
// every request, so editing it in the browser gains nothing.
const TOKEN_KEY = 'itam_token'
export const getToken = () => localStorage.getItem(TOKEN_KEY)
export const setToken = (t) => (t ? localStorage.setItem(TOKEN_KEY, t) : localStorage.removeItem(TOKEN_KEY))

// The auth provider registers a handler so any 401 (expired / revoked login) signs the user out.
let onUnauthorized = () => {}
export const setUnauthorizedHandler = (fn) => { onUnauthorized = fn }

async function send(method, path, body) {
  const headers = {}
  if (body) headers['Content-Type'] = 'application/json'
  const token = getToken()
  if (token) headers.Authorization = `Bearer ${token}`
  let res
  try {
    res = await fetch(BASE_URL + path, { method, headers, body: body ? JSON.stringify(body) : undefined })
  } catch {
    throw new ApiError(0, { error: { message: `Cannot reach the API at ${BASE_URL}. Is the backend running?` } })
  }
  if (res.status === 401 && path !== '/auth/login') onUnauthorized()
  return res
}

async function request(method, path, body) {
  const res = await send(method, path, body)
  const data = res.status === 204 ? null : await res.json().catch(() => null)
  if (!res.ok) throw new ApiError(res.status, data)
  return data
}

// Downloads a file (CSV export). A plain <a href> cannot send the login header,
// so we fetch it, then hand the browser a temporary blob URL.
async function download(path) {
  const res = await send('GET', path)
  if (!res.ok) throw new ApiError(res.status, await res.json().catch(() => null))
  const name = /filename="([^"]+)"/.exec(res.headers.get('Content-Disposition') || '')?.[1] || 'export.csv'
  const url = URL.createObjectURL(await res.blob())
  const a = Object.assign(document.createElement('a'), { href: url, download: name })
  document.body.appendChild(a)
  a.click()
  a.remove()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
  return name
}

// Build "?a=1&b=2", skipping empty values.
export function qs(params = {}) {
  const entries = Object.entries(params).filter(([, v]) => v !== '' && v !== null && v !== undefined)
  return entries.length ? '?' + new URLSearchParams(entries).toString() : ''
}

export const api = {
  get: (path) => request('GET', path),
  post: (path, body) => request('POST', path, body),
  patch: (path, body) => request('PATCH', path, body),
  put: (path, body) => request('PUT', path, body),
  download,
}
