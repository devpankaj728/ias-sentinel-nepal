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

export async function identifyPlantImage(file, latitude = null, longitude = null) {
  const formData = new FormData()
  formData.append('file', file)
  if (latitude !== null && latitude !== '') {
    formData.append('latitude', String(latitude))
  }
  if (longitude !== null && longitude !== '') {
    formData.append('longitude', String(longitude))
  }
  const { data } = await apiClient.post('/identify', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  })
  return data
}

export async function fetchIdentifications(limit = 20) {
  const { data } = await apiClient.get('/identifications', { params: { limit } })
  return data
}

export async function verifyIdentification(id, payload) {
  const { data } = await apiClient.post(`/identifications/${id}/verify`, payload)
  return data
}

export async function fetchModelsEvaluation() {
  const { data } = await apiClient.get('/models')
  return data
}

export async function fetchMapObservations(params = {}) {
  const { data } = await apiClient.get('/map/observations', { params })
  return data
}

export async function fetchMapBoundaries(level = 'adm1') {
  const { data } = await apiClient.get('/map/boundaries', { params: { level } })
  return data
}

export async function fetchMapProtectedAreas() {
  const { data } = await apiClient.get('/map/protected-areas')
  return data
}

export async function fetchMapStatistics() {
  const { data } = await apiClient.get('/map/statistics')
  return data
}

export async function fetchMapDistricts() {
  const { data } = await apiClient.get('/map/districts')
  return data
}

export async function fetchProtectedAreasMonitoring() {
  const { data } = await apiClient.get('/protected-areas/monitoring')
  return data
}

export async function fetchCitizenReports(statusFilter = null) {
  const { data } = await apiClient.get('/reports', {
    params: statusFilter ? { status: statusFilter } : {},
  })
  return data
}

export async function submitCitizenReport(formData) {
  const { data } = await apiClient.post('/reports', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  })
  return data
}

export async function reviewCitizenReport(reportId, payload, reviewerToken) {
  const { data } = await apiClient.put(`/reports/${reportId}/review`, payload, {
    headers: { 'X-Reviewer-Token': reviewerToken },
  })
  return data
}

// Phase 5 — Climate Change Intelligence Engine APIs
export async function fetchClimateScenarios() {
  const { data } = await apiClient.get('/climate/scenarios')
  return data
}

export async function fetchClimateComparison(speciesSlug = null) {
  const { data } = await apiClient.get('/climate/comparison', {
    params: speciesSlug ? { species_slug: speciesSlug } : {},
  })
  return data
}

export async function fetchClimateVariables() {
  const { data } = await apiClient.get('/climate/variables')
  return data
}

export async function fetchSuitabilityMap(params = {}) {
  const { data } = await apiClient.get('/suitability/map', { params })
  return data
}

export async function triggerSuitabilityPredict(payload) {
  const { data } = await apiClient.post('/suitability/predict', payload)
  return data
}

export async function fetchNewlySuitableAreas(params = {}) {
  const { data } = await apiClient.get('/climate/newly-suitable-areas', { params })
  return data
}

export async function fetchClimateDistrictSummary(params = {}) {
  const { data } = await apiClient.get('/climate/district-summary', { params })
  return data
}

export async function fetchEarlyWarningAlerts(params = {}) {
  const { data } = await apiClient.get('/alerts', { params })
  return data
}

export async function fetchInvestigationPriorities(params = {}) {
  const { data } = await apiClient.get('/investigation-priorities', { params })
  return data
}

export async function fetchEnvironmentalTrends() {
  const { data } = await apiClient.get('/trends/environmental')
  return data
}

export async function fetchSatelliteNdvi() {
  const { data } = await apiClient.get('/satellite/ndvi')
  return data
}

export async function fetchSpreadPathways() {
  const { data } = await apiClient.get('/pathways/corridors')
  return data
}

// Phase 6 — Species Profile, Reports (CSV/PDF), and Research Knowledge Centre APIs
export async function fetchSpeciesProfile(idOrSlug) {
  const { data } = await apiClient.get(`/species/${idOrSlug}/profile`)
  return data
}

export async function fetchReportsCatalog() {
  const { data } = await apiClient.get('/reports/catalog')
  return data
}

export function getReportExportUrl(reportType, format = 'csv', scenarioKey = 'ssp370__2041-2070') {
  const base = import.meta.env.VITE_API_BASE_URL || '/api'
  return `${base}/reports/export?report_type=${encodeURIComponent(reportType)}&format=${encodeURIComponent(format)}&scenario_key=${encodeURIComponent(scenarioKey)}`
}

export async function fetchKnowledgeDocuments() {
  const { data } = await apiClient.get('/knowledge/documents')
  return data
}

export async function searchKnowledge(q) {
  const { data } = await apiClient.get('/knowledge/search', { params: { q } })
  return data
}

export async function askKnowledge(question) {
  const { data } = await apiClient.post('/knowledge/ask', { question })
  return data
}

export default apiClient
