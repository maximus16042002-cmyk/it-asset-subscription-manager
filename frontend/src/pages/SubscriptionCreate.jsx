import { useNavigate } from 'react-router-dom'
import { api } from '../api'
import SubscriptionForm from '../components/SubscriptionForm'
import { useToast } from '../components/Toast'
import { ErrorBanner, Loading, PageHeader } from '../components/ui'
import { useFetch } from '../hooks/useFetch'

export default function SubscriptionCreate() {
  const navigate = useNavigate()
  const toast = useToast()
  const options = useFetch('/meta/options')

  async function create(payload) {
    const sub = await api.post('/subscriptions', payload)
    toast.success(`Subscription "${sub.subscription_name}" added`)
    navigate(`/subscriptions/${sub.id}`)
  }

  return (
    <>
      <PageHeader title="Add subscription" back={{ to: '/subscriptions', label: 'Subscriptions' }}
        subtitle="Cost is what you pay each billing cycle, in INR." />
      <div className="card card-pad">
        <ErrorBanner error={options.error} onRetry={options.reload} />
        {options.loading ? <Loading /> : (
          <SubscriptionForm options={options.data} onSubmit={create}
            onCancel={() => navigate('/subscriptions')} submitLabel="Add subscription" />
        )}
      </div>
    </>
  )
}
