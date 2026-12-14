import { useNavigate } from 'react-router-dom'
import { api } from '../api'
import AssetForm from '../components/AssetForm'
import { useToast } from '../components/Toast'
import { ErrorBanner, Loading, PageHeader } from '../components/ui'
import { useFetch } from '../hooks/useFetch'

export default function AssetCreate() {
  const navigate = useNavigate()
  const toast = useToast()
  const options = useFetch('/meta/options')

  async function create(payload) {
    const asset = await api.post('/assets', payload)
    toast.success(`Asset ${asset.asset_code} registered`)
    navigate(`/assets/${asset.id}`)
  }

  return (
    <>
      <PageHeader title="Register IT asset" back={{ to: '/assets', label: 'IT Assets' }}
        subtitle="Fields marked * are required. New assets are Available unless you assign them now." />
      <div className="card card-pad">
        <ErrorBanner error={options.error} onRetry={options.reload} />
        {options.loading ? <Loading /> : (
          <AssetForm mode="create" options={options.data} onSubmit={create}
            onCancel={() => navigate('/assets')} submitLabel="Register asset" />
        )}
      </div>
    </>
  )
}
