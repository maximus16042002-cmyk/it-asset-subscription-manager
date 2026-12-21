import { useState } from 'react'
import { Navigate, useLocation, useNavigate } from 'react-router-dom'
import { useAuth } from '../auth'
import { Field } from '../components/ui'

export default function Login() {
  const { user, login, notice } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const next = location.state?.from || '/'

  if (user) return <Navigate to={next} replace />

  async function submit(e) {
    e.preventDefault()
    if (!username.trim() || !password) { setError('Enter your username and password'); return }
    setBusy(true)
    setError('')
    try {
      await login(username, password)
      navigate(next, { replace: true })
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="login-page">
      <form className="card card-pad login-card" onSubmit={submit} noValidate>
        <div className="brand login-brand">
          <span className="brand-mark" aria-hidden="true">IT</span>
          <span><strong>Asset & Subscription</strong><small>Management System</small></span>
        </div>
        <h1>Sign in</h1>
        {notice && !error && <div className="alert alert-info" role="status">{notice}</div>}
        {error && <div className="alert alert-error" role="alert">{error}</div>}
        <Field label="Username" name="username">
          <input id="username" autoComplete="username" value={username} autoFocus
            onChange={(e) => setUsername(e.target.value)} />
        </Field>
        <Field label="Password" name="password">
          <input id="password" type="password" autoComplete="current-password" value={password}
            onChange={(e) => setPassword(e.target.value)} />
        </Field>
        <button className="btn btn-primary btn-block" disabled={busy}>{busy ? 'Signing in…' : 'Sign in'}</button>
        <p className="muted small login-demo">
          Demo accounts: <span className="mono">admin / Admin@2026</span> (full access) ·{' '}
          <span className="mono">viewer / Viewer@2026</span> (read only)
        </p>
      </form>
    </div>
  )
}
