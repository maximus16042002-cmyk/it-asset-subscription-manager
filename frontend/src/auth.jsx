// Who is signed in. useAuth() gives { user, isAdmin, login, logout }.
import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { api, getToken, setToken, setUnauthorizedHandler } from './api'
import { Loading } from './components/ui'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [checking, setChecking] = useState(Boolean(getToken()))
  const [notice, setNotice] = useState('')

  const logout = useCallback((message = '') => {
    setToken(null)
    setUser(null)
    setNotice(message)
  }, [])

  useEffect(() => {
    setUnauthorizedHandler(() => logout('Your session has ended. Please sign in again.'))
    if (!getToken()) return
    // A saved token from an earlier visit: check it is still valid.
    api.get('/auth/me').then(setUser).catch(() => setToken(null)).finally(() => setChecking(false))
  }, [logout])

  async function login(username, password) {
    const res = await api.post('/auth/login', { username, password })
    setToken(res.access_token)
    setNotice('')
    setUser(res.user)
    return res.user
  }

  if (checking) return <Loading label="Checking your sign-in…" />
  return (
    <AuthContext.Provider value={{ user, isAdmin: user?.role === 'Admin', login, logout, notice }}>
      {children}
    </AuthContext.Provider>
  )
}

export const useAuth = () => useContext(AuthContext)
