import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import { ChevronLeft, ChevronRight, Lock, MapPin, Trash2 } from 'lucide-react'
import {
  animalStatusLabel, deleteAdminFoundation, fetchAdminAnimals, fetchAdminConversations, fetchAdminFoundation, formatDateTime, keepingPlaceLabels,
} from '../services/admin'
import type { AdminAnimal, AdminConversation } from '../services/admin'
import { useAdminData } from '../hooks/useAdminData'
import ConfirmDeletionDialog from '../components/ConfirmDeletionDialog'
import Feedback from '../components/Feedback'
import VerifiedBadge from '../components/VerifiedBadge'

type Tab = 'animales' | 'conversaciones'

function Animals({ foundationId }: { foundationId: number }) {
  const { data, loading, error, retry } = useAdminData(signal => fetchAdminAnimals(foundationId, signal), [foundationId], 'No pudimos cargar los animales.')
  if (loading) return <Feedback kind="loading" title="Cargando animales…" />
  if (error) return <Feedback kind="error" title="No pudimos cargar los animales" description={error} actionLabel="Reintentar" onAction={retry} />
  if (!data || data.length === 0) return <Feedback kind="empty" title="Esta fundación no tiene animales" description="Cuando publique alguno, aparecerá aquí." />
  return <ul className="grid gap-4 md:grid-cols-2">{data.map(animal => <AnimalItem key={animal.id} animal={animal} />)}</ul>
}

function AnimalItem({ animal }: { animal: AdminAnimal }) {
  const place = animal.keeping_place_type ? keepingPlaceLabels[animal.keeping_place_type] : null
  const hasCoordinates = animal.latitude !== null && animal.longitude !== null
  return (
    <li className="rounded-2xl border border-base-200 bg-surface p-5">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="truncate font-semibold">{animal.name}</p>
          <p className="mt-1 text-sm capitalize text-base-500">{[animal.species, animal.breed, animal.gender, animal.size].filter(Boolean).join(' · ')}</p>
        </div>
        <span className="shrink-0 rounded-full bg-brand-50 px-2.5 py-1 text-xs font-medium text-brand-800">{animalStatusLabel(animal.status)}</span>
      </div>
      <div className="mt-4 rounded-xl bg-base-50 p-3 text-sm">
        <p className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-base-500"><Lock size={13} aria-hidden="true" />Ubicación interna</p>
        {place || animal.keeping_place_address || hasCoordinates ? (
          <>
            {place && <p className="mt-2 font-medium">{place}</p>}
            {animal.keeping_place_address && <p className="mt-1 flex items-start gap-1.5 text-base-600"><MapPin size={15} aria-hidden="true" className="mt-0.5 shrink-0" />{animal.keeping_place_address}</p>}
            {hasCoordinates && <p className="mt-1 text-xs text-base-500">{animal.latitude?.toFixed(5)}, {animal.longitude?.toFixed(5)}</p>}
          </>
        ) : <p className="mt-2 text-base-500">Sin ubicación registrada.</p>}
      </div>
    </li>
  )
}

function Conversations({ foundationId }: { foundationId: number }) {
  const { data, loading, error, retry } = useAdminData(signal => fetchAdminConversations(foundationId, signal), [foundationId], 'No pudimos cargar las conversaciones.')
  if (loading) return <Feedback kind="loading" title="Cargando conversaciones…" />
  if (error) return <Feedback kind="error" title="No pudimos cargar las conversaciones" description={error} actionLabel="Reintentar" onAction={retry} />
  if (!data || data.length === 0) return <Feedback kind="empty" title="Esta fundación no tiene conversaciones" description="Cuando alguien converse con ella, aparecerá aquí." />
  return (
    <>
      <p className="mb-4 flex items-start gap-2 rounded-xl border border-base-200 bg-surface p-4 text-sm text-base-600"><Lock size={16} aria-hidden="true" className="mt-0.5 shrink-0" />Abrir una conversación queda registrado en la auditoría: quién, cuándo y cuál.</p>
      <ul className="space-y-3">{data.map(conversation => <ConversationItem key={conversation.id} conversation={conversation} />)}</ul>
    </>
  )
}

function ConversationItem({ conversation }: { conversation: AdminConversation }) {
  return (
    <li>
      <Link to={`/admin/conversaciones/${conversation.id}`} className="flex flex-wrap items-center gap-x-6 gap-y-2 rounded-2xl border border-base-200 bg-surface p-5 transition-colors hover:border-brand-300 hover:bg-brand-50/40">
        <div className="min-w-0 flex-1 basis-48">
          <p className="truncate font-semibold">{conversation.user_name}</p>
          <p className="mt-1 text-sm text-base-500">{conversation.last_message_at ? `Último mensaje: ${formatDateTime(conversation.last_message_at)}` : 'Sin mensajes'}</p>
        </div>
        {conversation.closed && <span className="rounded-full bg-base-100 px-2.5 py-1 text-xs font-medium text-base-600">Cerrada</span>}
        <span className="text-sm text-base-600">{conversation.messages_count} {conversation.messages_count === 1 ? 'mensaje' : 'mensajes'}</span>
        <ChevronRight aria-hidden="true" size={18} className="text-base-400" />
      </Link>
    </li>
  )
}

export default function AdminFoundation() {
  const id = Number(useParams().id)
  const [tab, setTab] = useState<Tab>('animales')
  const [deleting, setDeleting] = useState(false)
  const navigate = useNavigate()
  const { data: foundation, loading, error, retry } = useAdminData(signal => fetchAdminFoundation(id, signal), [id], 'No pudimos cargar la fundación.')
  const tabs: { id: Tab; label: string; count: number | undefined }[] = [
    { id: 'animales', label: 'Animales', count: foundation?.animals_count },
    { id: 'conversaciones', label: 'Conversaciones', count: foundation?.conversations_count },
  ]

  return (
    <>
      <Link to="/admin" className="mb-6 inline-flex items-center gap-1 text-sm font-medium text-base-500 hover:text-base-900"><ChevronLeft size={16} aria-hidden="true" />Todas las fundaciones</Link>
      {loading && <Feedback kind="loading" title="Cargando fundación…" />}
      {error && <Feedback kind="error" title="No pudimos cargar la fundación" description={error} actionLabel="Reintentar" onAction={retry} />}
      {foundation && (
        <>
          <div className="mb-8">
            <p className="mb-2 text-[11px] font-bold uppercase tracking-[0.18em] text-brand-700">Administración</p>
            <h1 className="text-3xl font-bold tracking-tight sm:text-4xl">{foundation.name}</h1>
            <div className="mt-3 flex flex-wrap items-center gap-3 text-sm text-base-500"><span>{foundation.commune ?? 'Sin comuna'}</span><VerifiedBadge verified={foundation.is_verified} /><span>{foundation.applications_count} {foundation.applications_count === 1 ? 'postulación' : 'postulaciones'}</span></div>
            <button type="button" onClick={() => setDeleting(true)}
              className="mt-5 inline-flex items-center gap-2 rounded-xl border border-danger-200 px-4 py-2.5 text-sm font-medium text-danger-700 hover:bg-danger-50">
              <Trash2 size={16} aria-hidden="true" />Eliminar fundación
            </button>
          </div>
          {deleting && (
            <ConfirmDeletionDialog title={`¿Eliminar ${foundation.name}?`} confirmLabel="Eliminar fundación" onClose={() => setDeleting(false)}
              onConfirm={async reason => {
                await deleteAdminFoundation(foundation.id, reason)
                navigate('/admin', { state: { notice: `Eliminamos ${foundation.name} y todo lo suyo.` } })
              }}>
              <p>Se borra para siempre la fundación y todo lo suyo:</p>
              <ul className="list-disc space-y-1 pl-5">
                <li>Sus cuentas: ya no podrán iniciar sesión.</li>
                <li>Sus animales ({foundation.animals_count}), con sus fotos, postulaciones y favoritos.</li>
                <li>Sus conversaciones ({foundation.conversations_count}), preguntas del cuestionario y socios.</li>
              </ul>
              <p>Los reportes que había tomado vuelven a quedar disponibles para otras fundaciones.</p>
            </ConfirmDeletionDialog>
          )}
          <div role="tablist" aria-label="Secciones de la fundación" className="mb-6 flex gap-2 border-b border-base-200">
            {tabs.map(item => (
              <button key={item.id} role="tab" type="button" id={`tab-${item.id}`} aria-selected={tab === item.id} aria-controls={`panel-${item.id}`}
                onClick={() => setTab(item.id)}
                className={`-mb-px border-b-2 px-4 py-3 text-sm font-medium transition-colors ${tab === item.id ? 'border-brand-600 text-brand-800' : 'border-transparent text-base-500 hover:text-base-900'}`}>
                {item.label}{item.count !== undefined && <span className="ml-2 rounded-full bg-base-100 px-2 py-0.5 text-xs text-base-600">{item.count}</span>}
              </button>
            ))}
          </div>
          <div role="tabpanel" id={`panel-${tab}`} aria-labelledby={`tab-${tab}`}>
            {tab === 'animales' ? <Animals foundationId={id} /> : <Conversations foundationId={id} />}
          </div>
        </>
      )}
    </>
  )
}
