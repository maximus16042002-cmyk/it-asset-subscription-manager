import { Link } from 'react-router-dom'
import { EmptyState } from '../components/ui'

export default function NotFound() {
  return <EmptyState title="Page not found" hint="The address may be mistyped." action={<Link className="btn" to="/">Go to dashboard</Link>} />
}
