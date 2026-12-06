import assert from 'node:assert/strict'
import test from 'node:test'
import { labelList, reportConditionLabels, reportBehaviorLabels } from '../src/services/reportLabels.ts'

test('traduce valores conocidos al español', () => {
  assert.deepEqual(labelList(reportConditionLabels, ['bien', 'herido']), ['Bien', 'Herido'])
  assert.deepEqual(labelList(reportBehaviorLabels, ['tranquilo', 'agresivo']), ['Tranquilo', 'Agresivo'])
})
test('descarta valores desconocidos sin lanzar error', () => {
  assert.deepEqual(labelList(reportConditionLabels, ['bien', 'no_existe']), ['Bien'])
})
test('lista vacía devuelve lista vacía', () => {
  assert.deepEqual(labelList(reportConditionLabels, []), [])
})
