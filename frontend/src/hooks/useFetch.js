import { useCallback, useEffect, useState } from 'react'
import { api } from '../api'

// Loads `path` and re-loads whenever it changes.
// Returns { data, loading, error, reload, setData }.
export function useFetch(path) {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [version, setVersion] = useState(0)

  useEffect(() => {
    if (!path) return
    let cancelled = false // ignore late answers if the path changed meanwhile
    setLoading(true)
    setError(null)
    api.get(path)
      .then((d) => { if (!cancelled) setData(d) })
      .catch((e) => { if (!cancelled) setError(e) })
      .finally(() => { if (!cancelled) setLoading(false) })
    return () => { cancelled = true }
  }, [path, version])

  const reload = useCallback(() => setVersion((v) => v + 1), [])
  return { data, loading, error, reload, setData }
}
