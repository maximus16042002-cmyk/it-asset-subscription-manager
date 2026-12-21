import { useState } from 'react'
import { NavLink, Outlet, useLocation } from 'react-router-dom'
import { useAuth } from '../auth'

// Simple line icons (24x24 SVG paths).
const ICONS = {
  dashboard: 'M4 4h7v7H4zM13 4h7v4h-7zM13 10h7v10h-7zM4 13h7v7H4z',
  people: 'M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM2 21v-1a6 6 0 0 1 12 0v1M17 11a3 3 0 1 0 0-6M22 21v-1a5 5 0 0 0-4-4.9',
  laptop: 'M4 5h16v10H4zM2 19h20',
  repeat: 'M17 2l4 4-4 4M3 11V9a3 3 0 0 1 3-3h15M7 22l-4-4 4-4M21 13v2a3 3 0 0 1-3 3H3',
  wallet: 'M3 7h16a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2zM3 7l12-4 2 4M16 13h2',
  key: 'M15 7a4 4 0 1 1-3.9 4.9L3 20v-3h3v-3h3l1.1-1.1A4 4 0 0 1 15 7z',
}

const Icon = ({ name }) => (
  <svg className="nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"
    strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={ICONS[name]} /></svg>
)

const NAV = [
  { to: '/', label: 'Dashboard', icon: 'dashboard', end: true },
  { to: '/employees', label: 'Employees', icon: 'people' },
  { to: '/assets', label: 'IT Assets', icon: 'laptop' },
  { to: '/subscriptions', label: 'Subscriptions', icon: 'repeat' },
  { to: '/budget', label: 'Budget & Savings', icon: 'wallet' },
  { to: '/users', label: 'Users', icon: 'key', adminOnly: true },
]

export default function Layout() {
  const [open, setOpen] = useState(false)
  const location = useLocation()
  const { user, isAdmin, logout } = useAuth()

  return (
    <div className="shell">
      <aside className={`sidebar ${open ? 'open' : ''}`}>
        <div className="brand">
          <span className="brand-mark" aria-hidden="true">IT</span>
          <span>
            <strong>Asset & Subscription</strong>
            <small>Management System</small>
          </span>
        </div>
        <nav aria-label="Main">
          {NAV.filter((n) => !n.adminOnly || isAdmin).map((n) => (
            <NavLink key={n.to} to={n.to} end={n.end} onClick={() => setOpen(false)}
              className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}>
              <Icon name={n.icon} />{n.label}
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-user">
          <span className="avatar" aria-hidden="true">{user.full_name[0]}</span>
          <span className="sidebar-user-name">
            <strong>{user.full_name}</strong>
            <small>{user.username} · {isAdmin ? 'Admin' : 'Viewer (read only)'}</small>
          </span>
          <button className="btn btn-small" onClick={() => logout()}>Sign out</button>
        </div>
        <div className="sidebar-foot">All amounts in INR · dates in IST</div>
      </aside>

      <div className="main">
        <div className="topbar">
          <button className="icon-btn menu-btn" onClick={() => setOpen((o) => !o)} aria-label="Toggle menu">☰</button>
          <span className="topbar-title">IT Asset & Subscription Manager</span>
        </div>
        {open && <div className="scrim" onClick={() => setOpen(false)} />}
        <main className="content" key={location.pathname}>
          <Outlet />
        </main>
      </div>
    </div>
  )
}
