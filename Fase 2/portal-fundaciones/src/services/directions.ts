// "Cómo llegar": abre la ruta hasta ese punto en Google Maps (en el computador o en la app de mapas del
// teléfono), desde la ubicación de quien la abre. El mismo enlace que usa la app (shared/external_links.dart).
export function directionsUrl(latitude: number, longitude: number): string {
  const params = new URLSearchParams({ api: '1', destination: `${latitude},${longitude}` })
  return `https://www.google.com/maps/dir/?${params}`
}
