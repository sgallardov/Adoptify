import { REPORT_AGE_OPTIONS, REPORT_FILTER_DEFAULTS, hasActiveReportFilters } from '../services/reportFilters'
import type { ReportFilters } from '../services/reportFilters'
import { reportStatusLabels } from '../services/reports'

const speciesLabels: Record<ReportFilters['species'], string> = {
  todas: 'Todas', perro: 'Perro', gato: 'Gato', otro: 'Otro',
}

// HU-AO: filtros del mapa y la lista de reportes, por estado, especie y antigüedad; se pueden combinar y
// limpiar. El cambio vive en el estado del padre (Reports.tsx) para que mapa y lista queden siempre sincronizados.
export default function ReportFiltersBar({ filters, onChange }: {
  filters: ReportFilters
  onChange: (filters: ReportFilters) => void
}) {
  const active = hasActiveReportFilters(filters)
  return <div className="mb-5 flex flex-wrap items-end gap-4 rounded-2xl border border-base-200 bg-surface p-5">
    <div>
      <label htmlFor="filtro-estado" className="block text-xs font-semibold text-base-600">Estado</label>
      <select id="filtro-estado" value={filters.status} onChange={event => onChange({ ...filters, status: event.target.value as ReportFilters['status'] })}
        className="mt-2 rounded-xl border border-base-300 bg-surface px-3 py-2 text-sm">
        <option value="todos">Todos</option>
        <option value="reported">{reportStatusLabels.reported}</option>
        <option value="in_rescue">{reportStatusLabels.in_rescue}</option>
      </select>
    </div>
    <div>
      <label htmlFor="filtro-especie" className="block text-xs font-semibold text-base-600">Especie</label>
      <select id="filtro-especie" value={filters.species} onChange={event => onChange({ ...filters, species: event.target.value as ReportFilters['species'] })}
        className="mt-2 rounded-xl border border-base-300 bg-surface px-3 py-2 text-sm">
        {Object.entries(speciesLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
      </select>
    </div>
    <div>
      <label htmlFor="filtro-antiguedad" className="block text-xs font-semibold text-base-600">Antigüedad</label>
      <select id="filtro-antiguedad" value={filters.maxAgeHours ?? ''} onChange={event => onChange({ ...filters, maxAgeHours: event.target.value === '' ? null : Number(event.target.value) })}
        className="mt-2 rounded-xl border border-base-300 bg-surface px-3 py-2 text-sm">
        <option value="">Cualquiera</option>
        {REPORT_AGE_OPTIONS.map(hours => <option key={hours} value={hours}>Últimas {hours} horas</option>)}
      </select>
    </div>
    {active && <button type="button" onClick={() => onChange(REPORT_FILTER_DEFAULTS)} className="button-secondary">Limpiar filtros</button>}
  </div>
}
