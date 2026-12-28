import { Link } from 'react-router-dom'
import { buttonClasses } from '../components/styles'
import { PageHeader } from '../components/ui'

export default function NotFoundPage() {
  return (
    <div>
      <PageHeader title="Page not found" subtitle="There is nothing at this address." />
      <Link to="/" className={buttonClasses.primary}>
        Go to Upload
      </Link>
    </div>
  )
}
