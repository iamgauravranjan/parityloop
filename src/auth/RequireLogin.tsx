import { useState } from 'react'
import { Navigate, Outlet, useLocation } from 'react-router-dom'
import { useSession } from './session'

// Sends signed-out visitors to the login page, then back to the page they asked for.
// After signing out there is no way back: the next person may not be allowed to see that page.
export default function RequireLogin() {
  const session = useSession()
  const { pathname } = useLocation()
  const [startedSignedIn] = useState(session !== null)
  if (session) return <Outlet />
  return <Navigate to="/login" replace state={startedSignedIn ? null : { from: pathname }} />
}
