import { unreadBadge, unreadLabel } from '../services/unreadBadge'

// Contador +n de mensajes no leídos (en el menú y en cada chat de la lista). Sin mensajes nuevos no se muestra.
export default function UnreadBadge({ count, className = '' }: { count: number; className?: string }) {
  const text = unreadBadge(count)
  if (text === null) return null
  return <span className={`inline-flex min-w-7 shrink-0 items-center justify-center rounded-full bg-brand-600 px-1.5 py-0.5 text-xs font-bold text-on-accent ${className}`}>
    <span aria-hidden="true">{text}</span><span className="sr-only">{unreadLabel(count)}</span>
  </span>
}
