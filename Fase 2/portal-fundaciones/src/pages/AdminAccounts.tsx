import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { Building2, ChevronLeft, ChevronRight, Search, Trash2 } from 'lucide-react'
import { PAGE_SIZE, deleteAdminUser, fetchAdminUsers } from '../services/admin'
import type { AdminUser } from '../services/admin'
import { roleLabels } from '../services/adminDeletion'
import type { AccountRole } from '../services/adminDeletion'
import { useAdminData } from '../hooks/useAdminData'
import ConfirmDeletionDialog from '../components/ConfirmDeletionDialog'
import Feedback from '../components/Feedback'
import PageHeading from '../components/PageHeading'

type RoleFilter = AccountRole | ''
const roleFilters: { id: RoleFilter; label: string }[] = [
  { id: '', label: 'Todas' },
  { id: 'adopter', label: 'Adoptantes' },
  { id: 'foundation', label: 'Fundaciones' },
  { id: 'admin', label: 'Administración' },
]
const roleColors: Record<AccountRole, string> = {
  adopter: 'bg-base-100 text-base-700',
  foundation: 'bg-brand-50 text-brand-800',
  admin: 'bg-success-50 text-success-800',
}
const dateFormat = new Intl.DateTimeFormat('es-CL', { day: 'numeric', month: 'short', year: 'numeric' })

export default function AdminAccounts() {
  const [input, setInput] = useState('')
  const [search, setSearch] = useState('')
  const [role, setRole] = useState<RoleFilter>('')
  const [page, setPage] = useState(1)
  const [deleting, setDeleting] = useState<AdminUser | null>(null)
  const [notice, setNotice] = useState('')

  // La búsqueda espera a que se deje de escribir y vuelve a la primera página
  useEffect(() => {
    const timer = setTimeout(() => { setSearch(input); setPage(1) }, 300)
    return () => clearTimeout(timer)
  }, [input])

  const { data, loading, error, retry } = useAdminData(
    signal => fetchAdminUsers(search, role, page, signal), [search, role, page], 'No pudimos cargar las cuentas.',
  )
  const pages = data ? Math.max(1, Math.ceil(data.total / PAGE_SIZE)) : 1
  const filtered = Boolean(search || role)

  async function confirmDelete(reason: string) {
    if (!deleting) return
    await deleteAdminUser(deleting.id, reason)
    setNotice(`Eliminamos la cuenta de ${deleting.full_name}.`)
    setDeleting(null)
    // Si era la última de la página, vuelve a la anterior
    if (data && data.items.length === 1 && page > 1) setPage(page - 1)
    else retry()
  }

  return (
    <>
      <PageHeading eyebrow="Administración" title="Cuentas" description="Busca cuentas de adoptantes, fundaciones y administración, y elimina las falsas, duplicadas o que pidieron su baja." />

      <div className="mb-6 flex flex-wrap items-end gap-4">
        <label className="relative block w-full max-w-md">
          <span className="sr-only">Buscar cuenta</span>
          <Search aria-hidden="true" size={18} className="pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-base-400" />
          <input type="search" value={input} onChange={event => setInput(event.target.value)} placeholder="Buscar por nombre o correo"
            className="w-full rounded-xl border border-base-200 bg-surface py-3 pl-11 pr-4 text-sm outline-none focus:border-brand-500" />
        </label>
        <div role="group" aria-label="Filtrar por rol" className="flex flex-wrap gap-2">
          {roleFilters.map(({ id, label }) => (
            <button key={id || 'todas'} type="button" aria-pressed={role === id} onClick={() => { setRole(id); setPage(1) }}
              className={`rounded-full border px-4 py-2 text-sm font-medium ${role === id ? 'border-brand-600 bg-brand-50 text-brand-800' : 'border-base-200 bg-surface text-base-600 hover:border-base-300'}`}>
              {label}
            </button>
          ))}
        </div>
      </div>

      {notice && <div className="mb-5"><Feedback kind="success" title={notice} compact /></div>}
      {loading && !data && <Feedback kind="loading" title="Cargando cuentas…" />}
      {error && <Feedback kind="error" title="No pudimos cargar las cuentas" description={error} actionLabel="Reintentar" onAction={retry} />}
      {!error && data && data.items.length === 0 && (
        <Feedback kind="empty" title={filtered ? 'No encontramos cuentas con esa búsqueda' : 'Todavía no hay cuentas'}
          description={filtered ? 'Prueba con otro nombre, correo o rol.' : 'Cuando alguien se registre, aparecerá aquí.'} />
      )}
      {!error && data && data.items.length > 0 && (
        <>
          <ul aria-busy={loading} className={`space-y-3 transition-opacity ${loading ? 'opacity-60' : ''}`}>
            {data.items.map(account => (
              <li key={account.id} className="flex flex-wrap items-center gap-x-6 gap-y-3 rounded-2xl border border-base-200 bg-surface p-5">
                <div className="min-w-0 flex-1 basis-60">
                  <p className="truncate font-semibold">{account.full_name}{account.is_self && <span className="ml-2 text-sm font-normal text-base-500">(tú)</span>}</p>
                  <p className="mt-1 truncate text-sm text-base-500">{account.email}</p>
                  {account.foundation_id !== null && account.foundation_name && (
                    <Link to={`/admin/fundaciones/${account.foundation_id}`} className="mt-1 inline-flex items-center gap-1.5 text-sm text-brand-700 hover:underline">
                      <Building2 size={14} aria-hidden="true" />{account.foundation_name}
                    </Link>
                  )}
                </div>
                <span className={`rounded-full px-3 py-1 text-xs font-semibold ${roleColors[account.role]}`}>{roleLabels[account.role]}</span>
                <span className="text-sm text-base-500">Desde el {dateFormat.format(new Date(account.created_at))}</span>
                {account.is_self
                  ? <span className="text-sm text-base-500">No puedes eliminar tu propia cuenta</span>
                  : <button type="button" onClick={() => { setNotice(''); setDeleting(account) }}
                      aria-label={`Eliminar la cuenta de ${account.full_name}`}
                      className="inline-flex items-center gap-2 rounded-xl border border-danger-200 px-4 py-2.5 text-sm font-medium text-danger-700 hover:bg-danger-50">
                      <Trash2 size={16} aria-hidden="true" />Eliminar cuenta
                    </button>}
              </li>
            ))}
          </ul>
          <nav aria-label="Paginación" className="mt-6 flex items-center justify-between gap-4 text-sm text-base-600">
            <span>{data.total} {data.total === 1 ? 'cuenta' : 'cuentas'} · Página {page} de {pages}</span>
            <div className="flex gap-2">
              <button type="button" className="button-secondary" disabled={page <= 1 || loading} onClick={() => setPage(page - 1)}><ChevronLeft size={16} aria-hidden="true" />Anterior</button>
              <button type="button" className="button-secondary" disabled={page >= pages || loading} onClick={() => setPage(page + 1)}>Siguiente<ChevronRight size={16} aria-hidden="true" /></button>
            </div>
          </nav>
        </>
      )}

      {deleting && (
        <ConfirmDeletionDialog title={`¿Eliminar la cuenta de ${deleting.full_name}?`} confirmLabel="Eliminar cuenta"
          onConfirm={confirmDelete} onClose={() => setDeleting(null)}>
          <p>
            Se borran para siempre <strong>{deleting.email}</strong> y todo lo suyo: datos personales, postulaciones, conversaciones,
            favoritos, postulación como hogar temporal, reportes publicados y comentarios. La cuenta ya no podrá iniciar sesión.
          </p>
          {deleting.role === 'foundation' && (
            <p className="rounded-xl bg-base-50 p-3">
              Solo se elimina esta cuenta: la fundación {deleting.foundation_name ?? ''} sigue con sus animales. Para borrar la fundación completa,
              usa “Eliminar fundación” en su ficha.
            </p>
          )}
        </ConfirmDeletionDialog>
      )}
    </>
  )
}
