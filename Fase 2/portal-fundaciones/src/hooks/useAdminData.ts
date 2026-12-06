import { useEffect, useState } from 'react'
import { errorMessage } from '../services/api'

// Carga de solo lectura con estados loading / error / retry, igual que useAnimals
export function useAdminData<T>(load: (signal: AbortSignal) => Promise<T>, deps: unknown[], fallback: string) {
  const [data, setData] = useState<T | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    setLoading(true)
    setError('')
    load(controller.signal)
      .then(result => { if (!controller.signal.aborted) setData(result) })
      .catch(cause => { if (!controller.signal.aborted) setError(errorMessage(cause, fallback)) })
      .finally(() => { if (!controller.signal.aborted) setLoading(false) })
    return () => controller.abort()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, attempt])

  return { data, loading, error, retry: () => setAttempt(value => value + 1) }
}
