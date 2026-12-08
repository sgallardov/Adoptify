import type { LatLng } from './reportArea'

// Ruta en Google Maps desde donde esté la persona hasta el punto (HU-AY). Mismo formato que la app
// móvil (directionsUri de shared/external_links.dart): mantener los dos iguales.
export function directionsUrl(destination: LatLng): string {
  const params = new URLSearchParams({ api: '1', destination: `${destination.lat},${destination.lng}` })
  return `https://www.google.com/maps/dir/?${params.toString()}`
}
