import { useCallback, useEffect, useRef, useState } from 'react'

/**
 * Calls `fetcher` right away and then every `intervalMs` (pass null to only fetch once).
 * Changing `key` (e.g. a string built from the current filters) triggers an immediate refetch.
 */
export function usePolling<T>(fetcher: () => Promise<T>, intervalMs: number | null, key = '') {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState<string | null>(null)
  const fetcherRef = useRef(fetcher)
  const latestRequest = useRef(0)

  useEffect(() => {
    fetcherRef.current = fetcher
  })

  const refresh = useCallback(async () => {
    const requestId = ++latestRequest.current
    try {
      const result = await fetcherRef.current()
      // ignore slow responses from an older request (e.g. the user changed filters meanwhile)
      if (requestId !== latestRequest.current) return
      setData(result)
      setError(null)
    } catch (err) {
      if (requestId !== latestRequest.current) return
      setError(err instanceof Error ? err.message : 'Something went wrong')
    }
  }, [])

  useEffect(() => {
    refresh()
    if (intervalMs === null) return
    const id = setInterval(refresh, intervalMs)
    return () => clearInterval(id)
  }, [refresh, intervalMs, key])

  return { data, error, loading: data === null && error === null, refresh }
}
