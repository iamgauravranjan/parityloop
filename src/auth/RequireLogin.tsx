import { Navigate, Outlet, useLocation } from 'react-router-dom'
import { useSession } from './session'

// Sends signed-out visitors to the login page, then back to the page they asked for.
export default function RequireLogin() {
  const session = useSession()
  const { pathname } = useLocation()
  return session ? <Outlet /> : <Navigate to="/login" replace state={{ from: pathname }} />
}
