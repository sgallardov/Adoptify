import { useEffect, useState } from 'react'
import { fetchMyFoundation, fetchReports, reportStatusLabels, resolveReport, takeReport, untakeReport } from '../services/reports'
import { DEFAULT_REPORT_RADIUS_KM, NO_LOCATION_RADIUS_KM, REPORT_RADIUS_OPTIONS, reportSearchArea } from '../services/reportArea'
import { REPORT_FILTER_DEFAULTS, filterReports } from '../services/reportFilters'
import type { ReportFilters } from '../services/reportFilters'
import type { MyFoundation, Report } from '../services/reports'
import { errorMessage } from '../services/api'
import Feedback from '../components/Feedback'
import PageHeading from '../components/PageHeading'
import { useAuth } from '../hooks/useAuth'
import ReportDetailModal from '../components/ReportDetailModal'
import ReportFiltersBar from '../components/ReportFiltersBar'
import ReportsMap from '../components/ReportsMap'

export default function Reports() {
  const [reports, setReports] = useState<Report[] | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState<number | null>(null)
  const [attempt, setAttempt] = useState(0)
  const [radiusKm, setRadiusKm] = useState(DEFAULT_REPORT_RADIUS_KM)
  const [filters, setFilters] = useState<ReportFilters>(REPORT_FILTER_DEFAULTS)
  // undefined mientras se consulta la fundación de la sesión: hasta saber dónde está su sede no se piden reportes
  const [foundation, setFoundation] = useState<MyFoundation | null | undefined>(undefined)
  // Reporte elegido en el mapa: se abre su detalle en un modal (HU-AI)
  const [detailId, setDetailId] = useState<number | null>(null)
  const myFoundationId = foundation?.id ?? null
  // El administrador ve el mapa y los casos, pero no toma ni resuelve (HU-AD)
  const readOnly = useAuth().user?.role === 'admin'
  // Centro de la búsqueda: la sede de la fundación de la sesión
  const origin = foundation?.origin ?? null

  useEffect(() => {
    const controller = new AbortController()
    void fetchMyFoundation(controller.signal).then(data => { if (!controller.signal.aborted) setFoundation(data) })
    return () => controller.abort()
  }, [])

  // En desarrollo React monta y desmonta el efecto para detectar errores. La primera petición se aborta;
  // ese aborto no es un fallo de red y no debe dejar una alerta después de que otra petición sí cargó datos.
  useEffect(() => {
    if (foundation === undefined) return
    const controller = new AbortController()
    async function load() {
      setError('')
      try {
        // HU-Z: mismo criterio que el mapa de la app (la sede y el radio elegido; sin sede, Santiago a 100 km)
        const items = await fetchReports(reportSearchArea(origin, radiusKm), controller.signal)
        if (!controller.signal.aborted) setReports(items)
      } catch {
        if (!controller.signal.aborted) setError('No pudimos cargar los reportes cercanos.')
      }
    }
    void load()
    return () => controller.abort()
  }, [attempt, foundation, origin, radiusKm])
  async function action(id: number, run: (id: number) => Promise<Report>) {
    setBusy(id); setError('')
    try { const updated = await run(id); setReports(items => updated.status === 'resolved' ? items?.filter(item => item.id !== id) ?? null : items?.map(item => item.id === id ? { ...item, ...updated } : item) ?? null) }
    catch (cause) { setError(errorMessage(cause, 'No se pudo actualizar el reporte.')) }
    finally { setBusy(null) }
  }
  const detail = detailId !== null ? reports?.find(item => item.id === detailId) ?? null : null
  const filteredReports = reports ? filterReports(reports, filters) : null
  return <>
    <PageHeading eyebrow={readOnly ? 'Administración' : 'Respuesta coordinada'} title={readOnly ? 'Mapa y reportes' : 'Reportes cercanos'} description={readOnly ? 'Mira los reportes sin resolver y las veterinarias de la plataforma. Es una vista de solo lectura: los casos los toman las fundaciones.' : "Toma un caso para coordinar su rescate; si te equivocaste, puedes deshacer la toma. Los casos de otra fundación no se pueden tomar."} />
    <div className="mb-5 flex flex-wrap items-end justify-between gap-4 rounded-2xl border border-base-200 bg-surface p-5">
      <div>
        <h2 className="font-semibold">Zona de búsqueda</h2>
        <p className="mt-1 text-sm text-base-600">
          {origin
            ? `Reportes sin resolver a menos de ${radiusKm} km de la ubicación de tu fundación. Son los mismos que ve una persona en la app con esta ubicación y este radio.`
            : readOnly ? `Se muestran los reportes sin resolver a menos de ${NO_LOCATION_RADIUS_KM} km de Santiago, igual que la app cuando no tiene la ubicación de la persona.` : `Tu fundación no tiene ubicación registrada: se muestran los reportes sin resolver a menos de ${NO_LOCATION_RADIUS_KM} km de Santiago, igual que la app cuando no tiene tu ubicación.`}
        </p>
      </div>
      {origin && <div>
        <label htmlFor="radio-reportes" className="block text-xs font-semibold text-base-600">Radio de búsqueda</label>
        <select
          id="radio-reportes"
          value={radiusKm}
          onChange={event => { setReports(null); setRadiusKm(Number(event.target.value)) }}
          className="mt-2 rounded-xl border border-base-300 bg-surface px-3 py-2 text-sm"
        >
          {REPORT_RADIUS_OPTIONS.map(km => <option key={km} value={km}>{km} km</option>)}
        </select>
      </div>}
    </div>
    {reports !== null && <ReportFiltersBar filters={filters} onChange={setFilters} />}
    {foundation !== undefined && <ReportsMap center={origin ?? undefined} reports={filteredReports} onShowReport={setDetailId} />}
    {error && <div className="mb-5"><Feedback kind="error" title={error} actionLabel="Reintentar" onAction={() => setAttempt(value => value + 1)} /></div>}
    {reports === null && !error && <Feedback kind="loading" title="Cargando reportes…" />}
    {reports?.length === 0 && <Feedback kind="empty" title="No hay reportes cercanos" description={origin ? `No hay avisos sin resolver a menos de ${radiusKm} km de tu fundación. Prueba con un radio mayor.` : 'Los nuevos avisos aparecerán aquí.'} />}
    {reports !== null && reports.length > 0 && filteredReports?.length === 0 && <Feedback kind="empty" title="Ningún reporte coincide con los filtros" description="Prueba con otro estado, especie o antigüedad, o limpia los filtros." />}
    <div className="grid gap-4 lg:grid-cols-2">{filteredReports?.map(report => <article key={report.id} className="rounded-2xl border border-base-200 bg-surface p-5">
      <div className="flex items-start justify-between gap-3"><div><h2 className="font-semibold capitalize">{report.species ?? 'Mascota'} · {report.size ?? 'Tamaño no informado'}</h2><p className="mt-1 text-sm text-base-500">{reportStatusLabels[report.status]}</p></div><span className="rounded-full bg-danger-50 px-3 py-1 text-xs font-semibold text-danger-700">#{report.id}</span></div>
      <p className="mt-4 text-sm leading-6 text-base-700">{report.description}</p>
      {report.foundation_name && <p className="mt-3 text-sm font-medium text-success-800">Caso tomado por {report.foundation_name}</p>}
      {!report.foundation_name && report.seen_at && <p className="mt-3 text-sm text-base-600">Una fundación ya vio este reporte.</p>}
      <div className="mt-5"><button onClick={() => setDetailId(report.id)} className="button-secondary">Ver detalle</button></div>
    </article>)}</div>
    {detail && <ReportDetailModal report={detail} myFoundationId={myFoundationId} readOnly={readOnly} busy={busy === detail.id} onClose={() => setDetailId(null)}
      onTake={() => action(detail.id, takeReport)} onUntake={() => action(detail.id, untakeReport)} onResolve={() => action(detail.id, resolveReport)} />}
  </>
}
