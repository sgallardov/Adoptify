// Eliminar cuentas y fundaciones desde administración: reglas que se revisan antes de llamar a la API.

export type AccountRole = 'adopter' | 'foundation' | 'admin'

export const roleLabels: Record<AccountRole, string> = {
  adopter: 'Adoptante',
  foundation: 'Fundación',
  admin: 'Administración',
}

// Igual que la API: el motivo queda en la auditoría y debe decir algo (5 caracteres o más, sin contar espacios de sobra)
export const MIN_REASON = 5
export const MAX_REASON = 500

export function cleanReason(reason: string): string {
  return reason.split(/\s+/).filter(Boolean).join(' ')
}

export function reasonError(reason: string): string | null {
  const clean = cleanReason(reason)
  if (clean.length < MIN_REASON) return 'Escribe un motivo más detallado.'
  if (clean.length > MAX_REASON) return `El motivo puede tener como máximo ${MAX_REASON} caracteres.`
  return null
}
