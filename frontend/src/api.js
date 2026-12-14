// Every call to the backend goes through this file.
// The base URL comes from VITE_API_URL (see .env.example).
const BASE_URL = (import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000').replace(/\/$/, '')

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

async function request(method, path, body) {
  let res
  try {
    res = await fetch(BASE_URL + path, {
      method,
      headers: body ? { 'Content-Type': 'application/json' } : undefined,
      body: body ? JSON.stringify(body) : undefined,
    })
  } catch {
    throw new ApiError(0, { error: { message: `Cannot reach the API at ${BASE_URL}. Is the backend running?` } })
  }
  const data = res.status === 204 ? null : await res.json().catch(() => null)
  if (!res.ok) throw new ApiError(res.status, data)
  return data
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
}
