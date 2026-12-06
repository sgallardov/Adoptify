import { Link, useParams } from 'react-router'
import { ChevronLeft, Eye } from 'lucide-react'
import { fetchAdminConversation, formatDateTime } from '../services/admin'
import { useAdminData } from '../hooks/useAdminData'
import Feedback from '../components/Feedback'

// Conversación en solo lectura: sin campo de texto ni botones para escribir o borrar.
// Pedir los mensajes deja el registro de auditoría en el servidor.
export default function AdminConversation() {
  const id = Number(useParams().id)
  const { data, loading, error, retry } = useAdminData(signal => fetchAdminConversation(id, signal), [id], 'No pudimos cargar la conversación.')

  return (
    <>
      <Link to={data ? `/admin/fundaciones/${data.foundation_id}` : '/admin'} className="mb-6 inline-flex items-center gap-1 text-sm font-medium text-base-500 hover:text-base-900">
        <ChevronLeft size={16} aria-hidden="true" />{data ? data.foundation_name : 'Fundaciones'}
      </Link>
      {loading && <Feedback kind="loading" title="Cargando conversación…" />}
      {error && <Feedback kind="error" title="No pudimos cargar la conversación" description={error} actionLabel="Reintentar" onAction={retry} />}
      {data && (
        <>
          <div className="mb-6">
            <p className="mb-2 text-[11px] font-bold uppercase tracking-[0.18em] text-brand-700">Conversación</p>
            <h1 className="text-2xl font-bold tracking-tight sm:text-3xl">{data.foundation_name} · {data.user_name}</h1>
          </div>
          <p role="note" className="mb-6 flex items-start gap-2 rounded-xl border border-brand-200 bg-brand-50 p-4 text-sm text-brand-900">
            <Eye size={18} aria-hidden="true" className="mt-0.5 shrink-0" />Estás leyendo como administrador. Es una vista de solo lectura y este acceso queda registrado.
          </p>
          {data.truncated && <p className="mb-4 text-sm text-base-500">Se muestran solo los mensajes más recientes.</p>}
          {data.messages.length === 0
            ? <Feedback kind="empty" title="Esta conversación no tiene mensajes" />
            : (
              <ol aria-label="Mensajes" className="space-y-3">
                {data.messages.map(message => (
                  <li key={message.id} className={`flex ${message.from_foundation ? 'justify-start' : 'justify-end'}`}>
                    <div className={`max-w-[85%] rounded-2xl px-4 py-3 text-sm sm:max-w-[70%] ${message.from_foundation ? 'bg-base-100' : 'bg-brand-50 text-brand-900'}`}>
                      <p className="mb-1 text-xs font-semibold text-base-500">{message.from_foundation ? data.foundation_name : data.user_name}</p>
                      <p className="whitespace-pre-wrap break-words">{message.body}</p>
                      <p className="mt-2 text-[11px] text-base-500">{formatDateTime(message.created_at)}</p>
                    </div>
                  </li>
                ))}
              </ol>
            )}
          {data.closed && <p className="mt-6 text-sm text-base-500">Esta conversación está cerrada.</p>}
        </>
      )}
    </>
  )
}
