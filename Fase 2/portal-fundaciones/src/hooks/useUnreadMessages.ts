import { useCallback, useEffect, useState } from 'react'
import { useLocation } from 'react-router'
import { CONVERSATIONS_POLL_MS, fetchUnreadTotal, onMessagesRead } from '../services/conversations'
import { usePolling } from './usePolling'

/** Total de mensajes no leídos para el contador del menú. Se consulta al cambiar de página, cada 15 s
 *  mientras la pestaña está visible y apenas un chat queda leído. Un fallo deja el último valor. */
export function useUnreadMessages(): number {
  const [total, setTotal] = useState(0)
  const { pathname } = useLocation()

  const refresh = useCallback((signal?: AbortSignal) => {
    fetchUnreadTotal(signal).then(value => { if (!signal?.aborted) setTotal(value) }).catch(() => {})
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    refresh(controller.signal)
    return () => controller.abort()
  }, [pathname, refresh])

  useEffect(() => onMessagesRead(() => refresh()), [refresh])

  usePolling(signal => refresh(signal), CONVERSATIONS_POLL_MS, [])

  return total
}
