import { useEffect, useState } from 'react'
import { Link, useLocation } from 'react-router'
import { ChevronLeft, ChevronRight, MessageCircle, PawPrint, Search, FileText } from 'lucide-react'
import { PAGE_SIZE, fetchAdminFoundations } from '../services/admin'
import { useAdminData } from '../hooks/useAdminData'
import Feedback from '../components/Feedback'
import PageHeading from '../components/PageHeading'
import VerifiedBadge from '../components/VerifiedBadge'

export default function Admin() {
  const [input, setInput] = useState('')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)
  // Aviso al volver de eliminar una fundación desde su ficha
  const notice = (useLocation().state as { notice?: string } | null)?.notice

  // La búsqueda espera a que se deje de escribir y vuelve a la primera página
  useEffect(() => {
    const timer = setTimeout(() => { setSearch(input); setPage(1) }, 300)
    return () => clearTimeout(timer)
  }, [input])

  const { data, loading, error, retry } = useAdminData(
    signal => fetchAdminFoundations(search, page, signal), [search, page], 'No pudimos cargar las fundaciones.',
  )
  const pages = data ? Math.max(1, Math.ceil(data.total / PAGE_SIZE)) : 1

  return (
    <>
      <PageHeading eyebrow="Administración" title="Fundaciones" description="Supervisa las fundaciones de la plataforma, sus animales y sus conversaciones. Desde la ficha de cada una puedes eliminarla." />
      {notice && <div className="mb-5"><Feedback kind="success" title={notice} compact /></div>}
      <label className="relative mb-6 block max-w-md">
        <span className="sr-only">Buscar fundación</span>
        <Search aria-hidden="true" size={18} className="pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-base-400" />
        <input type="search" value={input} onChange={event => setInput(event.target.value)} placeholder="Buscar por nombre o comuna"
          className="w-full rounded-xl border border-base-200 bg-surface py-3 pl-11 pr-4 text-sm outline-none focus:border-brand-500" />
      </label>

      {loading && !data && <Feedback kind="loading" title="Cargando fundaciones…" />}
      {error && <Feedback kind="error" title="No pudimos cargar las fundaciones" description={error} actionLabel="Reintentar" onAction={retry} />}
      {!error && data && data.items.length === 0 && (
        <Feedback kind="empty" title={search ? 'No encontramos fundaciones con esa búsqueda' : 'Todavía no hay fundaciones'}
          description={search ? 'Prueba con otro nombre o comuna.' : 'Cuando se registren, aparecerán aquí.'} />
      )}
      {!error && data && data.items.length > 0 && (
        <>
          <ul aria-busy={loading} className={`space-y-3 transition-opacity ${loading ? 'opacity-60' : ''}`}>
            {data.items.map(foundation => (
              <li key={foundation.id}>
                <Link to={`/admin/fundaciones/${foundation.id}`}
                  className="flex flex-wrap items-center gap-x-6 gap-y-3 rounded-2xl border border-base-200 bg-surface p-5 transition-colors hover:border-brand-300 hover:bg-brand-50/40">
                  <div className="min-w-0 flex-1 basis-56">
                    <p className="truncate font-semibold">{foundation.name}</p>
                    <p className="mt-1 text-sm text-base-500">{foundation.commune ?? 'Sin comuna'}</p>
                  </div>
                  <VerifiedBadge verified={foundation.is_verified} />
                  <dl className="flex gap-5 text-sm text-base-600">
                    <div className="flex items-center gap-1.5" title="Animales"><PawPrint size={16} aria-hidden="true" /><dt className="sr-only">Animales</dt><dd>{foundation.animals_count}</dd></div>
                    <div className="flex items-center gap-1.5" title="Postulaciones"><FileText size={16} aria-hidden="true" /><dt className="sr-only">Postulaciones</dt><dd>{foundation.applications_count}</dd></div>
                    <div className="flex items-center gap-1.5" title="Conversaciones"><MessageCircle size={16} aria-hidden="true" /><dt className="sr-only">Conversaciones</dt><dd>{foundation.conversations_count}</dd></div>
                  </dl>
                  <ChevronRight aria-hidden="true" size={18} className="text-base-400" />
                </Link>
              </li>
            ))}
          </ul>
          <nav aria-label="Paginación" className="mt-6 flex items-center justify-between gap-4 text-sm text-base-600">
            <span>{data.total} {data.total === 1 ? 'fundación' : 'fundaciones'} · Página {page} de {pages}</span>
            <div className="flex gap-2">
              <button type="button" className="button-secondary" disabled={page <= 1 || loading} onClick={() => setPage(page - 1)}><ChevronLeft size={16} aria-hidden="true" />Anterior</button>
              <button type="button" className="button-secondary" disabled={page >= pages || loading} onClick={() => setPage(page + 1)}>Siguiente<ChevronRight size={16} aria-hidden="true" /></button>
            </div>
          </nav>
        </>
      )}
    </>
  )
}
