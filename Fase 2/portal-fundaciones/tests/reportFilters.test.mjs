import assert from 'node:assert/strict'
import test from 'node:test'
import { REPORT_FILTER_DEFAULTS, filterReports, hasActiveReportFilters } from '../src/services/reportFilters.ts'

const now = new Date('2026-12-06T12:00:00Z')

function report(overrides) {
  return {
    id: 1, species: 'perro', size: 'mediano', color: 'café', weight_kg: null, features: null,
    conditions: [], behaviors: [], photo_url: null, description: '', status: 'reported',
    foundation_name: null, seen_at: null, taken_at: null, taken_by_foundation_id: null,
    latitude: -33.45, longitude: -70.65, created_at: now.toISOString(),
    ...overrides,
  }
}

test('sin filtros activos devuelve todos los reportes', () => {
  const reports = [report({ id: 1 }), report({ id: 2, species: 'gato' })]
  assert.deepEqual(filterReports(reports, REPORT_FILTER_DEFAULTS, now), reports)
  assert.equal(hasActiveReportFilters(REPORT_FILTER_DEFAULTS), false)
})

test('filtra por estado', () => {
  const reports = [report({ id: 1, status: 'reported' }), report({ id: 2, status: 'in_rescue' })]
  const result = filterReports(reports, { ...REPORT_FILTER_DEFAULTS, status: 'in_rescue' }, now)
  assert.deepEqual(result.map(r => r.id), [2])
})

test('filtra por especie', () => {
  const reports = [report({ id: 1, species: 'perro' }), report({ id: 2, species: 'gato' }), report({ id: 3, species: 'otro' })]
  const result = filterReports(reports, { ...REPORT_FILTER_DEFAULTS, species: 'gato' }, now)
  assert.deepEqual(result.map(r => r.id), [2])
})

test('filtra por antigüedad máxima en horas', () => {
  const reports = [
    report({ id: 1, created_at: new Date(now.getTime() - 1 * 60 * 60 * 1000).toISOString() }), // 1h
    report({ id: 2, created_at: new Date(now.getTime() - 30 * 60 * 60 * 1000).toISOString() }), // 30h
  ]
  const result = filterReports(reports, { ...REPORT_FILTER_DEFAULTS, maxAgeHours: 24 }, now)
  assert.deepEqual(result.map(r => r.id), [1])
})

test('combina los tres filtros a la vez', () => {
  const reports = [
    report({ id: 1, status: 'reported', species: 'gato', created_at: now.toISOString() }),
    report({ id: 2, status: 'reported', species: 'perro', created_at: now.toISOString() }),
    report({ id: 3, status: 'in_rescue', species: 'gato', created_at: now.toISOString() }),
    report({ id: 4, status: 'reported', species: 'gato', created_at: new Date(now.getTime() - 100 * 60 * 60 * 1000).toISOString() }),
  ]
  const result = filterReports(reports, { status: 'reported', species: 'gato', maxAgeHours: 48 }, now)
  assert.deepEqual(result.map(r => r.id), [1])
})

test('limpiar filtros vuelve a los valores por defecto', () => {
  const active = { status: 'in_rescue', species: 'gato', maxAgeHours: 24 }
  assert.equal(hasActiveReportFilters(active), true)
  assert.deepEqual(REPORT_FILTER_DEFAULTS, { status: 'todos', species: 'todas', maxAgeHours: null })
})
