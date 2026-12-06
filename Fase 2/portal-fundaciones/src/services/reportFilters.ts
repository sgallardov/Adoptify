import type { Report } from './reports'

// HU-AO: filtros del mapa y la lista de la sección de reportes. Se aplican en el portal, sobre los
// reportes ya cargados (fetchReports ya trae solo los no resueltos dentro del radio elegido).
export type ReportFilters = {
  status: Report['status'] | 'todos'
  species: 'perro' | 'gato' | 'otro' | 'todas'
  maxAgeHours: number | null
}

export const REPORT_FILTER_DEFAULTS: ReportFilters = { status: 'todos', species: 'todas', maxAgeHours: null }

// Antigüedad del reporte desde que se creó; null = sin límite. Coherente con el TTL de reports (0004_...).
export const REPORT_AGE_OPTIONS: number[] = [24, 48, 72]

export function hasActiveReportFilters(filters: ReportFilters): boolean {
  return filters.status !== REPORT_FILTER_DEFAULTS.status
    || filters.species !== REPORT_FILTER_DEFAULTS.species
    || filters.maxAgeHours !== REPORT_FILTER_DEFAULTS.maxAgeHours
}

function matchesReportFilters(report: Report, filters: ReportFilters, now: Date): boolean {
  if (filters.status !== 'todos' && report.status !== filters.status) return false
  if (filters.species !== 'todas' && report.species !== filters.species) return false
  if (filters.maxAgeHours !== null) {
    const ageHours = (now.getTime() - new Date(report.created_at).getTime()) / (1000 * 60 * 60)
    if (ageHours > filters.maxAgeHours) return false
  }
  return true
}

export function filterReports(reports: Report[], filters: ReportFilters, now: Date = new Date()): Report[] {
  return reports.filter(report => matchesReportFilters(report, filters, now))
}
