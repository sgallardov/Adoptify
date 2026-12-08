import assert from 'node:assert/strict'
import test from 'node:test'
import { cleanReason, reasonError, roleLabels } from '../src/services/adminDeletion.ts'

test('el motivo se envía sin espacios de sobra', () => {
  assert.equal(cleanReason('  Cuenta   duplicada \n de prueba '), 'Cuenta duplicada de prueba')
})
test('pide un motivo de al menos 5 caracteres, sin contar espacios', () => {
  assert.equal(reasonError(''), 'Escribe un motivo más detallado.')
  assert.equal(reasonError('   a b   '), 'Escribe un motivo más detallado.')
  assert.equal(reasonError('Spam!'), null)
})
test('el motivo tiene un máximo de 500 caracteres', () => {
  assert.equal(reasonError('a'.repeat(500)), null)
  assert.equal(reasonError('a'.repeat(501)), 'El motivo puede tener como máximo 500 caracteres.')
})
test('los roles se muestran en español', () => {
  assert.deepEqual(roleLabels, { adopter: 'Adoptante', foundation: 'Fundación', admin: 'Administración' })
})
