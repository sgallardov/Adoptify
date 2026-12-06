import { Navigate } from 'react-router'
import { useAuth } from '../hooks/useAuth'
import Dashboard from './Dashboard'

// El administrador no tiene fundación propia: su inicio es la vista de administración
export default function Home() {
  const { user } = useAuth()
  if (user?.role === 'admin') return <Navigate to="/admin" replace />
  return <Dashboard />
}
