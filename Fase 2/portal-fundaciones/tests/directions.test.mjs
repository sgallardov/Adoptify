import assert from 'node:assert/strict'
import test from 'node:test'
import { directionsUrl } from '../src/services/directions.ts'

test('arma la ruta de Google Maps hasta el punto, igual que la app', () => {
  assert.equal(
    directionsUrl(-33.4172, -70.5476),
    'https://www.google.com/maps/dir/?api=1&destination=-33.4172%2C-70.5476',
  )
})
test('el destino va en orden latitud, longitud', () => {
  const url = new URL(directionsUrl(-45.5712, -72.0685))
  assert.equal(url.searchParams.get('destination'), '-45.5712,-72.0685')
  assert.equal(url.searchParams.get('api'), '1')
})
