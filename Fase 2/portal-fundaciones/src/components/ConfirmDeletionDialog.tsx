import { useEffect, useRef, useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import { Trash2, X } from 'lucide-react'
import { errorMessage } from '../services/api'
import { MAX_REASON, reasonError } from '../services/adminDeletion'

// Confirmar una eliminación desde administración: explica qué se borra y pide el motivo, que queda en la
// auditoría. Usa <dialog> nativo como QuestionnaireDialog: atrapa el foco, cierra con Esc y oscurece el fondo.
export default function ConfirmDeletionDialog({ title, confirmLabel, children, onConfirm, onClose }: {
  title: string
  confirmLabel: string
  children: ReactNode
  // Si falla, el error se muestra en el diálogo y se puede reintentar
  onConfirm: (reason: string) => Promise<void>
  onClose: () => void
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [reason, setReason] = useState('')
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)

  // Sin cleanup: cerrar en el cleanup dispararía onClose en el doble montaje de StrictMode
  useEffect(() => {
    const element = dialog.current
    if (element && !element.open) element.showModal()
  }, [])

  async function submit(event: FormEvent) {
    event.preventDefault()
    if (saving) return
    const invalid = reasonError(reason)
    if (invalid) { setError(invalid); return }
    setSaving(true)
    setError('')
    try {
      await onConfirm(reason)
    } catch (cause) {
      setError(errorMessage(cause, 'No se pudo eliminar. Inténtalo nuevamente.'))
      setSaving(false)
    }
  }

  return <dialog ref={dialog} onClose={onClose} onCancel={event => { if (saving) event.preventDefault() }} aria-labelledby="confirm-deletion-title"
    className="m-auto w-[min(32rem,calc(100vw-2rem))] rounded-3xl border border-base-200 bg-surface p-0 text-base-900 shadow-xl backdrop:bg-black/50">
    <form onSubmit={submit} className="flex max-h-[85vh] flex-col">
      <header className="flex items-start gap-3 border-b border-base-200 px-6 py-5">
        <h2 id="confirm-deletion-title" className="min-w-0 flex-1 text-lg font-bold">{title}</h2>
        <button type="button" disabled={saving} onClick={() => dialog.current?.close()} aria-label="Cerrar" className="rounded-lg p-2 text-base-500 hover:bg-base-100"><X size={18} /></button>
      </header>
      <div className="space-y-4 overflow-y-auto px-6 py-5 text-sm text-base-700">
        {children}
        <p className="font-semibold text-danger-700">No se puede deshacer.</p>
        <label className="block font-medium text-base-900">Motivo (queda en la auditoría)
          <textarea value={reason} onChange={event => setReason(event.target.value)} rows={3} maxLength={MAX_REASON + 50} autoFocus disabled={saving}
            aria-invalid={Boolean(error)} aria-describedby={error ? 'confirm-deletion-error' : undefined}
            placeholder="Por ejemplo: cuenta duplicada, pidió su baja o datos falsos"
            className="mt-2 w-full rounded-xl border border-base-200 bg-surface px-4 py-3 text-sm font-normal outline-none focus:border-brand-500" />
        </label>
        {error && <p id="confirm-deletion-error" role="alert" className="text-danger-700">{error}</p>}
      </div>
      <footer className="flex flex-wrap justify-end gap-3 border-t border-base-200 px-6 py-5">
        <button type="button" disabled={saving} onClick={() => dialog.current?.close()} className="button-secondary">Cancelar</button>
        <button type="submit" disabled={saving}
          className="inline-flex items-center justify-center gap-2 rounded-xl bg-danger-600 px-5 py-3 text-sm font-semibold text-on-accent transition-opacity hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-60">
          <Trash2 size={16} aria-hidden="true" />{saving ? 'Eliminando…' : confirmLabel}
        </button>
      </footer>
    </form>
  </dialog>
}
