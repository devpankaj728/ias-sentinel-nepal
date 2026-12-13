import axios from 'axios'

const apiClient = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || '/api',
  timeout: 180000,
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
  const { data } = await apiClient.get('/data/sources')
  return data
}

export async function fetchDataStatistics() {
  const { data } = await apiClient.get('/data/statistics')
  return data
}

export async function fetchDataQuality() {
  const { data } = await apiClient.get('/data/quality')
  return data
}

export async function fetchDatasetsInventory() {
  const { data } = await apiClient.get('/data/datasets')
  return data
}

export async function triggerGbifImport() {
  const { data } = await apiClient.post('/data/import/gbif')
  return data
}

export async function triggerInatImport() {
  const { data } = await apiClient.post('/data/import/inaturalist')
  return data
}

export async function triggerEnvironmentalImport() {
  const { data } = await apiClient.post('/data/import/environmental')
  return data
}

export async function triggerPlantnetAudit() {
  const { data } = await apiClient.post('/data/inspect/plantnet')
  return data
}

export async function uploadTabularFile(file, sourceLabel, licenseSummary) {
  const formData = new FormData()
  formData.append('file', file)
  formData.append('source_label', sourceLabel || 'uploaded_csv_xlsx')
  formData.append('license_summary', licenseSummary || 'User-uploaded dataset (attribution required)')
  const { data } = await apiClient.post('/data/upload', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  })
  return data
}

export function getExportUrl(format = 'csv') {
  const base = import.meta.env.VITE_API_BASE_URL || '/api'
  return `${base}/data/export?format=${encodeURIComponent(format)}`
}

export default apiClient
