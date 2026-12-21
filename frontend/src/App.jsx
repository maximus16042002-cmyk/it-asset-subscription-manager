import { Navigate, Route, Routes, useLocation } from 'react-router-dom'
import { useAuth } from './auth'
import Layout from './components/Layout'
import Dashboard from './pages/Dashboard'
import Employees from './pages/Employees'
import AssetList from './pages/AssetList'
import AssetCreate from './pages/AssetCreate'
import AssetDetail from './pages/AssetDetail'
import SubscriptionList from './pages/SubscriptionList'
import SubscriptionCreate from './pages/SubscriptionCreate'
import SubscriptionDetail from './pages/SubscriptionDetail'
import Budget from './pages/Budget'
import Users from './pages/Users'
import Login from './pages/Login'
import NotFound from './pages/NotFound'

// Signed-out visitors go to /login and come back to the page they wanted afterwards.
function RequireLogin({ children }) {
  const { user } = useAuth()
  const location = useLocation()
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />
  return children
}

// Pages that only change data. The API enforces this too; this just avoids showing a useless form.
function AdminOnly({ children }) {
  const { isAdmin } = useAuth()
  return isAdmin ? children : <Navigate to="/" replace />
}

export default function App() {
  return (
    <Routes>
      <Route path="login" element={<Login />} />
      <Route element={<RequireLogin><Layout /></RequireLogin>}>
        <Route index element={<Dashboard />} />
        <Route path="employees" element={<Employees />} />
        <Route path="assets" element={<AssetList />} />
        <Route path="assets/new" element={<AdminOnly><AssetCreate /></AdminOnly>} />
        <Route path="assets/:id" element={<AssetDetail />} />
        <Route path="subscriptions" element={<SubscriptionList />} />
        <Route path="subscriptions/new" element={<AdminOnly><SubscriptionCreate /></AdminOnly>} />
        <Route path="subscriptions/:id" element={<SubscriptionDetail />} />
        <Route path="budget" element={<Budget />} />
        <Route path="users" element={<AdminOnly><Users /></AdminOnly>} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  )
}
