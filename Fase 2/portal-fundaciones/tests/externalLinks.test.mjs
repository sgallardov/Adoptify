import assert from 'node:assert/strict'
import test from 'node:test'
import { directionsUrl } from '../src/services/externalLinks.ts'

// El mismo formato que la app móvil (directionsUri de shared/external_links.dart): mantener los dos iguales.
test('arma la URL de Google Maps con el mismo formato que la app', () => {
  assert.equal(
    directionsUrl({ lat: -33.45, lng: -70.65 }),
    'https://www.google.com/maps/dir/?api=1&destination=-33.45%2C-70.65',
  )
})
