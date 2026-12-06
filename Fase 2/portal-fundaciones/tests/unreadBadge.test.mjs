import assert from 'node:assert/strict'
import test from 'node:test'
import { unreadBadge, unreadLabel } from '../src/services/unreadBadge.ts'

test('sin mensajes nuevos no hay contador', () => {
  assert.equal(unreadBadge(0), null)
  assert.equal(unreadBadge(-1), null)
  assert.equal(unreadBadge(Number.NaN), null)
})
test('con mensajes nuevos muestra +n', () => {
  assert.equal(unreadBadge(1), '+1')
  assert.equal(unreadBadge(12), '+12')
})
test('desde 100 se queda en +99', () => {
  assert.equal(unreadBadge(99), '+99')
  assert.equal(unreadBadge(250), '+99')
})
test('el lector de pantalla oye la cantidad en palabras', () => {
  assert.equal(unreadLabel(1), '1 mensaje sin leer')
  assert.equal(unreadLabel(3), '3 mensajes sin leer')
})
