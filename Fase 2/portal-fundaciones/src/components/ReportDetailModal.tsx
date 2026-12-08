import { useEffect, useRef, useState } from 'react'
import { CheckCircle2, HandHeart, Navigation, PawPrint, Undo2, X } from 'lucide-react'
import { directionsUrl } from '../services/directions'
import { canResolve, reportAction } from '../services/reportActions'
import { reportStatusLabels } from '../services/reports'
import type { Report } from '../services/reports'
import { labelList, reportConditionLabels, reportBehaviorLabels, reportSizeLabels } from '../services/reportLabels'
import { mediaUrl } from '../services/uploads'

// Detalle de un reporte (HU-AI): se abre al hacer clic en su marcador o popup en el mapa, sin bajar en la
// página. Usa <dialog> nativo: atrapa el foco, cierra con Esc y oscurece el fondo (ver QuestionnaireDialog).
export default function ReportDetailModal({ report, myFoundationId, readOnly = false, busy, onClose, onTake, onUntake, onResolve }: {
  report: Report
  myFoundationId: number | null
  // Administración solo mira: sin tomar, deshacer ni resolver (HU-AD)
  readOnly?: boolean
  busy: boolean
  onClose: () => void
  onTake: () => void
  onUntake: () => void
  onResolve: () => void
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [photoFailed, setPhotoFailed] = useState(false)
  const photo = mediaUrl(report.photo_url)
  const conditions = labelList(reportConditionLabels, report.conditions)
  const behaviors = labelList(reportBehaviorLabels, report.behaviors)
  const action = readOnly ? null : reportAction(report, myFoundationId)
  const resolvable = !readOnly && canResolve(report, myFoundationId)

  useEffect(() => {
    const element = dialog.current
    if (element && !element.open) element.showModal()
  }, [])

  return <dialog ref={dialog} onClose={onClose} aria-labelledby="report-detail-title"
    className="m-auto w-[min(32rem,calc(100vw-2rem))] rounded-3xl border border-base-200 bg-surface p-0 text-base-900 shadow-xl backdrop:bg-black/50">
    <div className="flex max-h-[85vh] flex-col">
      <header className="flex items-start gap-3 border-b border-base-200 px-6 py-5">
        <div className="min-w-0 flex-1">
          <p className="text-xs font-semibold uppercase tracking-wide text-brand-700">Reporte #{report.id}</p>
          <h2 id="report-detail-title" className="mt-1 text-lg font-bold capitalize">
            {report.species ?? 'Mascota'} · {report.size ? reportSizeLabels[report.size] ?? report.size : 'Tamaño no informado'}
          </h2>
          <p className="mt-1 text-sm text-base-500">{reportStatusLabels[report.status]}</p>
        </div>
        <button type="button" onClick={() => dialog.current?.close()} aria-label="Cerrar detalle del reporte" className="rounded-lg p-2 text-base-500 hover:bg-base-100"><X size={18} /></button>
      </header>

      <div className="overflow-y-auto px-6 py-5">
        <div className="flex h-48 w-full items-center justify-center overflow-hidden rounded-2xl bg-base-100">
          {photoFailed || !photo
            ? <PawPrint size={60} className="text-base-300" aria-label="Foto del reporte no disponible" />
            : <img src={photo} alt={`Foto del reporte #${report.id}`} onError={() => setPhotoFailed(true)} className="h-full w-full object-cover" />}
        </div>

        <dl className="mt-4 space-y-2 text-sm">
          {report.color && <div><dt className="font-semibold text-base-600">Color</dt><dd>{report.color}</dd></div>}
          {report.weight_kg != null && <div><dt className="font-semibold text-base-600">Peso aproximado</dt><dd>{report.weight_kg} kg</dd></div>}
          {report.features && <div><dt className="font-semibold text-base-600">Características</dt><dd>{report.features}</dd></div>}
          {conditions.length > 0 && <div><dt className="font-semibold text-base-600">Estado</dt><dd>{conditions.join(', ')}</dd></div>}
          {behaviors.length > 0 && <div><dt className="font-semibold text-base-600">Comportamiento</dt><dd>{behaviors.join(', ')}</dd></div>}
          <div><dt className="font-semibold text-base-600">Comentarios</dt><dd>{report.description}</dd></div>
        </dl>

        {report.foundation_name && <p className="mt-4 text-sm font-medium text-success-800">Caso tomado por {report.foundation_name}</p>}
        {!report.foundation_name && report.seen_at && <p className="mt-4 text-sm text-base-600">Una fundación ya vio este reporte.</p>}

        {/* Último avistamiento: la ruta se abre en Google Maps, como el botón "Cómo llegar" de la app */}
        <a href={directionsUrl(report.latitude, report.longitude)} target="_blank" rel="noopener noreferrer"
          className="button-secondary mt-4" aria-label="Cómo llegar al último avistamiento (abre Google Maps en otra pestaña)">
          <Navigation size={16} aria-hidden="true" />Cómo llegar
        </a>
      </div>

      {(action || resolvable) && <footer className="flex flex-wrap gap-3 border-t border-base-200 px-6 py-5">
        {action === 'take' && <button disabled={busy} onClick={onTake} className="button-primary"><HandHeart size={16} />Lo tomamos</button>}
        {action === 'untake' && <button disabled={busy} onClick={onUntake} className="button-secondary"><Undo2 size={16} />Deshacer toma</button>}
        {resolvable && <button disabled={busy} onClick={onResolve} className="button-secondary"><CheckCircle2 size={16} />Marcar como resuelto</button>}
      </footer>}
    </div>
  </dialog>
}
