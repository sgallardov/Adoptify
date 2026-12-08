import { BrowserRouter, Route, Routes } from 'react-router'
import AuthProvider from './components/AuthProvider'
import RequireAuth from './components/RequireAuth'
import RequireRole from './components/RequireRole'
import Layout from './components/Layout'
import Login from './pages/Login'
import ApplyFoundation from './pages/ApplyFoundation'
import Animals from './pages/Animals'
import AnimalDetail from './pages/AnimalDetail'
import AnimalForm from './pages/AnimalForm'
import Foundation from './pages/Foundation'
import Reports from './pages/Reports'
import FosterApplications from './pages/FosterApplications'
import Messages from './pages/Messages'
import Admin from './pages/Admin'
import AdminApplications from './pages/AdminApplications'
import AdminAccounts from './pages/AdminAccounts'
import AdminFoundation from './pages/AdminFoundation'
import AdminConversation from './pages/AdminConversation'
import Home from './pages/Home'
import NotFound from './pages/NotFound'

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Routes>
          <Route path="login" element={<Login />} />
          <Route path="postular" element={<ApplyFoundation />} />
          <Route element={<RequireAuth roles={['foundation', 'admin']} />}>
            <Route element={<Layout />}>
              <Route index element={<Home />} />
              <Route path="animales" element={<Animals />} />
              <Route path="animales/nuevo" element={<AnimalForm />} />
              <Route path="animales/:id/editar" element={<AnimalForm />} />
              <Route path="animales/:id" element={<AnimalDetail />} />
              <Route path="fundacion" element={<Foundation />} />
              <Route path="reportes" element={<Reports />} />
              <Route path="hogares-temporales" element={<FosterApplications />} />
              <Route path="mensajes" element={<Messages />} />
              <Route path="mensajes/:id" element={<Messages />} />
              <Route path="admin" element={<RequireRole role="admin" />}>
                <Route index element={<Admin />} />
                <Route path="postulaciones" element={<AdminApplications />} />
                <Route path="cuentas" element={<AdminAccounts />} />
                <Route path="fundaciones/:id" element={<AdminFoundation />} />
                <Route path="conversaciones/:id" element={<AdminConversation />} />
              </Route>
              <Route path="*" element={<NotFound />} />
            </Route>
          </Route>
        </Routes>
      </AuthProvider>
    </BrowserRouter>
  )
}
