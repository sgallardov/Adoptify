// Contador +n de mensajes no leídos. Sin mensajes nuevos no se muestra; desde 100 se muestra +99.
export function unreadBadge(count: number): string | null {
  if (!Number.isFinite(count) || count <= 0) return null
  return `+${Math.min(Math.floor(count), 99)}`
}

// Lo que lee el lector de pantalla en vez de "+n"
export function unreadLabel(count: number): string {
  return count === 1 ? '1 mensaje sin leer' : `${count} mensajes sin leer`
}
