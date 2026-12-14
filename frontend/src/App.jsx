import { Route, Routes } from 'react-router-dom'
import Layout from './components/Layout'
import Dashboard from './pages/Dashboard'
import Employees from './pages/Employees'
import AssetList from './pages/AssetList'
import AssetCreate from './pages/AssetCreate'
import AssetDetail from './pages/AssetDetail'
import SubscriptionList from './pages/SubscriptionList'
import SubscriptionCreate from './pages/SubscriptionCreate'
import SubscriptionDetail from './pages/SubscriptionDetail'
import NotFound from './pages/NotFound'

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Dashboard />} />
        <Route path="employees" element={<Employees />} />
        <Route path="assets" element={<AssetList />} />
        <Route path="assets/new" element={<AssetCreate />} />
        <Route path="assets/:id" element={<AssetDetail />} />
        <Route path="subscriptions" element={<SubscriptionList />} />
        <Route path="subscriptions/new" element={<SubscriptionCreate />} />
        <Route path="subscriptions/:id" element={<SubscriptionDetail />} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  )
}
