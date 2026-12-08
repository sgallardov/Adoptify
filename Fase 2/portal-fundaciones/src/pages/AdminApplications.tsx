import { useState } from 'react'
import { Building2, Calendar, Check, Globe, Mail, MapPin, Phone, User, X } from 'lucide-react'
import {
  approveFoundationApplication, fetchFoundationApplications, rejectFoundationApplication,
} from '../services/admin'
import type { FoundationApplication, FoundationApplicationStatus } from '../services/admin'
import { useAdminData } from '../hooks/useAdminData'
import { errorMessage } from '../services/api'
import Feedback from '../components/Feedback'
import PageHeading from '../components/PageHeading'

type Filter = FoundationApplicationStatus | ''
const filters: { id: Filter; label: string }[] = [
  { id: 'pending', label: 'Pendientes' },
  { id: 'approved', label: 'Aprobadas' },
  { id: 'rejected', label: 'Rechazadas' },
  { id: '', label: 'Todas' },
]
const badgeColors: Record<FoundationApplicationStatus, string> = {
  pending: 'bg-brand-50 text-brand-800',
  approved: 'bg-success-50 text-success-800',
  rejected: 'bg-base-100 text-base-600',
}
const statusLabels: Record<FoundationApplicationStatus, string> = { pending: 'Pendiente', approved: 'Aprobada', rejected: 'Rechazada' }
const dateFormat = new Intl.DateTimeFormat('es-CL', { day: 'numeric', month: 'short', year: 'numeric' })

export default function AdminApplications() {
  const [filter, setFilter] = useState<Filter>('pending')
  const { data, loading, error, retry } = useAdminData(
    signal => fetchFoundationApplications(filter, signal), [filter], 'No pudimos cargar las postulaciones.',
  )
  const [items, setItems] = useState<FoundationApplication[] | null>(null)
  const [busy, setBusy] = useState<number | null>(null)
  const [actionError, setActionError] = useState('')
  const [reasonFor, setReasonFor] = useState<number | null>(null)
  const [reason, setReason] = useState('')

  // Copia local para reflejar aprobar/rechazar sin esperar una nueva carga
  const visible = items ?? data

  async function approve(id: number) {
    setBusy(id)
    setActionError('')
    try {
      const updated = await approveFoundationApplication(id)
      setItems((visible ?? []).map(item => (item.id === id ? updated : item)))
    } catch (cause) {
      setActionError(errorMessage(cause, 'No se pudo aprobar la postulación.'))
    } finally {
      setBusy(null)
    }
  }

  async function reject(id: number) {
    if (reason.trim().length < 5) {
      setActionError('Escribe un motivo más detallado.')
      return
    }
    setBusy(id)
    setActionError('')
    try {
      const updated = await rejectFoundationApplication(id, reason.trim())
      setItems((visible ?? []).map(item => (item.id === id ? updated : item)))
      setReasonFor(null)
      setReason('')
    } catch (cause) {
      setActionError(errorMessage(cause, 'No se pudo rechazar la postulación.'))
    } finally {
      setBusy(null)
    }
  }

  return (
    <>
      <PageHeading eyebrow="Administración" title="Postulaciones" description="Fundaciones nuevas que piden registrarse en Adoptify. Al aprobar se crea su cuenta y se le avisa por correo." />

      <div role="group" aria-label="Filtrar por estado" className="mb-6 flex flex-wrap gap-2">
        {filters.map(({ id, label }) => (
          <button key={id || 'todas'} type="button" aria-pressed={filter === id} onClick={() => { setFilter(id); setItems(null) }}
            className={`rounded-full border px-4 py-2 text-sm font-medium ${filter === id ? 'border-brand-600 bg-brand-50 text-brand-800' : 'border-base-200 bg-surface text-base-600 hover:border-base-300'}`}>
            {label}
          </button>
        ))}
      </div>

      {actionError && <div className="mb-5"><Feedback kind="error" title={actionError} compact /></div>}
      {loading && !visible && <Feedback kind="loading" title="Cargando postulaciones…" />}
      {error && <Feedback kind="error" title="No pudimos cargar las postulaciones" description={error} actionLabel="Reintentar" onAction={retry} />}
      {!error && visible && visible.length === 0 && (
        <Feedback kind="empty" title="No hay postulaciones aquí" description="Cuando una fundación postule desde el login, aparecerá en este listado." />
      )}

      <div className="grid gap-4 lg:grid-cols-2">
        {visible?.map(application => (
          <article key={application.id} className="rounded-2xl border border-base-200 bg-surface p-5" aria-labelledby={`postulacion-${application.id}`}>
            <div className="flex items-start justify-between gap-3">
              <div className="min-w-0">
                <h2 id={`postulacion-${application.id}`} className="flex items-center gap-1.5 font-semibold"><Building2 size={16} aria-hidden="true" className="text-base-400" />{application.foundation_name}</h2>
                <p className="mt-1 flex items-center gap-1.5 text-xs text-base-500"><Calendar size={13} aria-hidden="true" />Postuló el {dateFormat.format(new Date(application.created_at))}</p>
              </div>
              <span className={`shrink-0 rounded-full px-3 py-1 text-xs font-semibold ${badgeColors[application.status]}`}>{statusLabels[application.status]}</span>
            </div>

            <dl className="mt-4 space-y-2 text-sm">
              <div className="flex items-center gap-2"><User size={15} aria-hidden="true" className="shrink-0 text-base-400" /><dd>{application.contact_name}</dd></div>
              <div className="flex items-center gap-2"><Mail size={15} aria-hidden="true" className="shrink-0 text-base-400" /><dd><a href={`mailto:${application.contact_email}`} className="text-brand-600 hover:text-brand-700">{application.contact_email}</a></dd></div>
              <div className="flex items-center gap-2"><Phone size={15} aria-hidden="true" className="shrink-0 text-base-400" /><dd><a href={`tel:${application.contact_phone}`} className="text-brand-600 hover:text-brand-700">{application.contact_phone}</a></dd></div>
              <div className="flex items-start gap-2"><MapPin size={15} aria-hidden="true" className="mt-0.5 shrink-0 text-base-400" /><dd>{application.address}, {application.commune}</dd></div>
              {application.website && <div className="flex items-center gap-2"><Globe size={15} aria-hidden="true" className="shrink-0 text-base-400" /><dd><a href={application.website} target="_blank" rel="noreferrer" className="text-brand-600 hover:text-brand-700">{application.website}</a></dd></div>}
            </dl>

            <p className="mt-4 rounded-xl bg-base-50 p-4 text-sm leading-6 text-base-700">{application.description}</p>
            <p className="mt-2 text-xs text-base-500">RUT: {application.rut}</p>

            {application.status === 'rejected' && application.rejection_reason && (
              <p className="mt-3 rounded-xl border border-base-200 bg-base-50 p-3 text-sm text-base-600"><strong>Motivo del rechazo:</strong> {application.rejection_reason}</p>
            )}

            {application.status === 'pending' && (
              <div className="mt-5">
                {reasonFor === application.id ? (
                  <div className="space-y-2">
                    <label className="block text-sm font-medium">Motivo del rechazo
                      <textarea className="mt-2 w-full rounded-xl border border-base-200 bg-surface px-4 py-2 text-sm" value={reason} onChange={e => setReason(e.target.value)} rows={2} autoFocus />
                    </label>
                    <div className="flex gap-2">
                      <button type="button" disabled={busy === application.id} onClick={() => reject(application.id)} className="button-primary"><X size={16} />Confirmar rechazo</button>
                      <button type="button" onClick={() => { setReasonFor(null); setReason('') }} className="button-secondary">Cancelar</button>
                    </div>
                  </div>
                ) : (
                  <div className="flex flex-wrap gap-2">
                    <button type="button" disabled={busy === application.id} onClick={() => approve(application.id)} className="button-primary"><Check size={16} />Aprobar</button>
                    <button type="button" disabled={busy === application.id} onClick={() => setReasonFor(application.id)} className="button-secondary"><X size={16} />Rechazar</button>
                  </div>
                )}
              </div>
            )}
          </article>
        ))}
      </div>
    </>
  )
}
