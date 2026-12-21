// Small shared UI pieces used across pages.
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { useToast } from './Toast'

export function PageHeader({ title, subtitle, actions, back }) {
  return (
    <header className="page-header">
      <div>
        {back && <Link to={back.to} className="back-link">← {back.label}</Link>}
        <h1>{title}</h1>
        {subtitle && <p className="muted">{subtitle}</p>}
      </div>
      {actions && <div className="page-actions">{actions}</div>}
    </header>
  )
}

export function Loading({ label = 'Loading…' }) {
  return (
    <div className="loading" role="status" aria-live="polite">
      <span className="spinner" aria-hidden="true" /> {label}
    </div>
  )
}

export function ErrorBanner({ error, onRetry }) {
  if (!error) return null
  const notFound = error.status === 404
  return (
    <div className="alert alert-error" role="alert">
      <strong>{notFound ? 'Not found.' : 'Something went wrong.'}</strong> {error.message}
      {onRetry && !notFound && <button className="btn btn-small" onClick={onRetry}>Try again</button>}
    </div>
  )
}

export function EmptyState({ title, hint, action }) {
  return (
    <div className="empty">
      <div className="empty-icon" aria-hidden="true">∅</div>
      <p className="empty-title">{title}</p>
      {hint && <p className="muted">{hint}</p>}
      {action}
    </div>
  )
}

const BADGE_TONE = {
  Active: 'green', Available: 'green',
  Assigned: 'blue',
  'Under Maintenance': 'amber', Expired: 'amber',
  Retired: 'gray', Inactive: 'gray', Cancelled: 'gray',
}

export function StatusBadge({ value }) {
  return <span className={`badge badge-${BADGE_TONE[value] || 'gray'}`}>{value}</span>
}

// Label + input + error message, wired up for accessibility.
export function Field({ label, name, error, hint, required, children }) {
  return (
    <div className={`field ${error ? 'has-error' : ''}`}>
      <label htmlFor={name}>{label}{required && <span className="req" aria-hidden="true"> *</span>}</label>
      {children}
      {error ? <p className="field-error" id={`${name}-error`}>{error}</p> : hint && <p className="field-hint">{hint}</p>}
    </div>
  )
}

export function Modal({ title, onClose, children, width = 520 }) {
  useEffect(() => {
    const onKey = (e) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])
  return (
    <div className="modal-backdrop" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className="modal" role="dialog" aria-modal="true" aria-label={title} style={{ maxWidth: width }}>
        <div className="modal-head">
          <h2>{title}</h2>
          <button className="icon-btn" onClick={onClose} aria-label="Close">×</button>
        </div>
        {children}
      </div>
    </div>
  )
}

export function ConfirmDialog({ title, message, confirmLabel = 'Confirm', busy, onConfirm, onCancel }) {
  return (
    <Modal title={title} onClose={onCancel} width={440}>
      <p>{message}</p>
      <div className="form-actions">
        <button className="btn" onClick={onCancel} disabled={busy}>Cancel</button>
        <button className="btn btn-primary" onClick={onConfirm} disabled={busy}>{busy ? 'Working…' : confirmLabel}</button>
      </div>
    </Modal>
  )
}

// Wraps a <table> so it scrolls sideways on small screens instead of breaking the layout.
export function TableWrap({ children }) {
  return <div className="table-wrap">{children}</div>
}

export function UtilizationBar({ pct, low }) {
  return (
    <div className="util" title={`${pct}% of licenses in use`}>
      <div className="util-track"><div className={`util-fill ${low ? 'low' : ''}`} style={{ width: `${Math.min(pct, 100)}%` }} /></div>
      <span className={`util-label ${low ? 'low' : ''}`}>{pct}%{low && ' · Low'}</span>
    </div>
  )
}

// "Export CSV" button for list pages. `path` is the export URL with the page's current filters.
export function ExportButton({ path }) {
  const toast = useToast()
  const [busy, setBusy] = useState(false)
  async function run() {
    setBusy(true)
    try {
      const name = await api.download(path)
      toast.success(`Downloaded ${name}`)
    } catch (e) {
      toast.error(e.message)
    } finally {
      setBusy(false)
    }
  }
  return <button className="btn" onClick={run} disabled={busy}>{busy ? 'Exporting…' : 'Export CSV'}</button>
}
