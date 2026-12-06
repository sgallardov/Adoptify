import { Navigate, Outlet } from 'react-router'
import { useAuth } from '../hooks/useAuth'

// Dentro de RequireAuth: quien no tiene el rol no ve la ruta y vuelve al inicio, sin cerrarle la sesión.
// El permiso real lo revisa la API (403 en todos los /admin).
export default function RequireRole({ role }: { role: string }) {
  const { user } = useAuth()
  if (user?.role !== role) return <Navigate to="/" replace />
  return <Outlet />
}
