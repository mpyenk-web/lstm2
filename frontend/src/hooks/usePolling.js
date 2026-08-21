import { useState, useEffect, useCallback, useRef } from 'react'

export function usePolling(fetchFn, interval = 8000) {
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const [loading, setLoading] = useState(true)
  const mountedRef = useRef(true)

  const fetch = useCallback(async () => {
    try {
      const result = await fetchFn()
      if (mountedRef.current) {
        setData(result)
        setError(null)
      }
    } catch (e) {
      if (mountedRef.current) {
        const detail = e?.response?.data?.detail
        const msg = typeof detail === 'object' ? detail?.error_code : detail
        setError(msg || e?.message || 'Gagal mengambil data')
      }
    } finally {
      if (mountedRef.current) setLoading(false)
    }
  }, [fetchFn])

  useEffect(() => {
    mountedRef.current = true
    fetch()
    const id = setInterval(fetch, interval)
    return () => {
      mountedRef.current = false
      clearInterval(id)
    }
  }, [fetch, interval])

  return { data, error, loading, refetch: fetch }
}
