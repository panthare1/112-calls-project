// One place for the backend address, so it is not repeated in every fetch().
// Set VITE_API_URL in .env to point at another server; otherwise use the local one.
export const API_URL = import.meta.env.VITE_API_URL ?? 'http://127.0.0.1:8000'

// Small helper: builds the query string, fetches, and throws a clear error
// if the server answers with an error status (fetch() alone does not do that).
export async function apiGet(path, params = {}) {
  const query = new URLSearchParams(params).toString()
  const url = query ? `${API_URL}${path}?${query}` : `${API_URL}${path}`

  const response = await fetch(url)
  if (!response.ok) {
    throw new Error(`Request to ${path} failed (HTTP ${response.status})`)
  }
  return response.json()
}
