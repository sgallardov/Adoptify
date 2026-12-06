import { BadgeCheck, CircleDashed } from 'lucide-react'

// El RUT nunca se muestra en administración: solo se confirma si la fundación está verificada
export default function VerifiedBadge({ verified }: { verified: boolean }) {
  return verified
    ? <span className="inline-flex items-center gap-1 rounded-full bg-success-50 px-2.5 py-1 text-xs font-medium text-success-800"><BadgeCheck size={14} aria-hidden="true" />Verificada</span>
    : <span className="inline-flex items-center gap-1 rounded-full bg-base-100 px-2.5 py-1 text-xs font-medium text-base-600"><CircleDashed size={14} aria-hidden="true" />Sin verificar</span>
}
