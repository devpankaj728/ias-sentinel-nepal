import axios from 'axios'

const apiClient = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || '/api',
  timeout: 10000,
})

export async function fetchHealth() {
  const { data } = await apiClient.get('/health')
  return data
}

export async function fetchOverview() {
  const { data } = await apiClient.get('/overview')
  return data
}

export async function fetchSpecies(targetOnly = false) {
  const { data } = await apiClient.get('/species', {
    params: { target_only: targetOnly },
  })
  return data
}

export async function fetchSpeciesById(idOrSlug) {
  const { data } = await apiClient.get(`/species/${idOrSlug}`)
  return data
}

export async function createSpecies(payload) {
  const { data } = await apiClient.post('/species', payload)
  return data
}

export async function fetchObservations(params = {}) {
  const { data } = await apiClient.get('/observations', { params })
  return data
}

export async function createObservation(payload) {
  const { data } = await apiClient.post('/observations', payload)
  return data
}

export async function fetchDataSources() {
  const { data } = await apiClient.get('/data-sources')
  return data
}

export default apiClient
