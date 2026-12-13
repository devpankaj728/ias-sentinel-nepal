import { useCallback, useEffect, useState } from 'react'
import { BrowserRouter, Route, Routes } from 'react-router-dom'
import Layout from './components/Layout'
import { MODULE_ROUTES } from './data/modules'
import AboutProject from './pages/AboutProject'
import CitizenReporting from './pages/CitizenReporting'
import ClimateChangeAnalysis from './pages/ClimateChangeAnalysis'
import CurrentSuitability from './pages/CurrentSuitability'
import EarlyWarningSystem from './pages/EarlyWarningSystem'
import EnvironmentalDataExplorer from './pages/EnvironmentalDataExplorer'
import FutureScenarios from './pages/FutureScenarios'
import HistoricalTrends from './pages/HistoricalTrends'
import InvestigationPriorities from './pages/InvestigationPriorities'
import KnowledgeCentre from './pages/KnowledgeCentre'
import NepalDistributionMap from './pages/NepalDistributionMap'
import NewlySuitableAreas from './pages/NewlySuitableAreas'
import OverviewDashboard from './pages/OverviewDashboard'
import PlannedModulePage from './pages/PlannedModulePage'
import PlantIdentification from './pages/PlantIdentification'
import ProtectedAreaMonitoring from './pages/ProtectedAreaMonitoring'
import ReportsDownloads from './pages/ReportsDownloads'
import SatelliteMonitoring from './pages/SatelliteMonitoring'
import SpeciesExplorer from './pages/SpeciesExplorer'
import SpreadPathways from './pages/SpreadPathways'
import {
  fetchDataSources,
  fetchHealth,
  fetchObservations,
  fetchOverview,
  fetchSpecies,
} from './services/api'

const ACTIVE_SLUGS = new Set([
  'overview',
  'plant-identification',
  'species-explorer',
  'climate-analysis',
  'current-suitability',
  'future-scenarios',
  'newly-suitable-areas',
  'distribution-map',
  'protected-areas',
  'citizen-reporting',
  'early-warning',
  'priority-ranking',
  'environmental-data',
  'historical-trends',
  'satellite-monitoring',
  'spread-pathways',
  'knowledge-centre',
  'reports-downloads',
  'about',
])

export default function App() {
  const [health, setHealth] = useState(null)
  const [overview, setOverview] = useState(null)
  const [speciesData, setSpeciesData] = useState(null)
  const [dataSources, setDataSources] = useState(null)
  const [observationsData, setObservationsData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  const loadAll = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const [h, ov, sp, ds, obs] = await Promise.all([
        fetchHealth(),
        fetchOverview(),
        fetchSpecies(false),
        fetchDataSources(),
        fetchObservations(),
      ])
      setHealth(h)
      setOverview(ov)
      setSpeciesData(sp)
      setDataSources(ds)
      setObservationsData(obs)
    } catch (err) {
      setError(err?.message || 'API request failed')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    loadAll()
  }, [loadAll])

  return (
    <BrowserRouter>
      <Layout health={health} overview={overview}>
        <Routes>
          <Route
            path="/"
            element={
              <OverviewDashboard
                overview={overview}
                speciesData={speciesData}
                dataSources={dataSources}
                observationsData={observationsData}
                loading={loading}
                error={error}
              />
            }
          />
          <Route
            path="/plant-identification"
            element={
              <PlantIdentification
                speciesData={speciesData}
                onObservationCreated={loadAll}
              />
            }
          />
          <Route
            path="/species-explorer"
            element={
              <SpeciesExplorer
                speciesData={speciesData}
                onRefresh={loadAll}
              />
            }
          />
          <Route
            path="/distribution-map"
            element={<NepalDistributionMap speciesData={speciesData} />}
          />
          <Route
            path="/protected-areas"
            element={<ProtectedAreaMonitoring />}
          />
          <Route
            path="/citizen-reporting"
            element={
              <CitizenReporting
                speciesData={speciesData}
                onReportUpdated={loadAll}
              />
            }
          />
          <Route
            path="/environmental-data"
            element={
              <EnvironmentalDataExplorer
                dataSources={dataSources}
                onDataMutated={loadAll}
              />
            }
          />
          <Route
            path="/climate-analysis"
            element={<ClimateChangeAnalysis speciesData={speciesData} />}
          />
          <Route
            path="/current-suitability"
            element={<CurrentSuitability speciesData={speciesData} />}
          />
          <Route
            path="/future-scenarios"
            element={<FutureScenarios />}
          />
          <Route
            path="/newly-suitable-areas"
            element={<NewlySuitableAreas />}
          />
          <Route
            path="/early-warning"
            element={<EarlyWarningSystem />}
          />
          <Route
            path="/priority-ranking"
            element={<InvestigationPriorities />}
          />
          <Route
            path="/historical-trends"
            element={<HistoricalTrends />}
          />
          <Route
            path="/satellite-monitoring"
            element={<SatelliteMonitoring />}
          />
          <Route
            path="/spread-pathways"
            element={<SpreadPathways />}
          />
          <Route
            path="/knowledge-centre"
            element={<KnowledgeCentre />}
          />
          <Route
            path="/reports-downloads"
            element={<ReportsDownloads />}
          />
          <Route
            path="/about"
            element={<AboutProject overview={overview} />}
          />
          {MODULE_ROUTES.filter((m) => !ACTIVE_SLUGS.has(m.slug)).map((mod) => (
            <Route
              key={mod.slug}
              path={mod.path}
              element={
                <PlannedModulePage
                  slug={mod.slug}
                  title={mod.name}
                  overview={overview}
                />
              }
            />
          ))}
        </Routes>
      </Layout>
    </BrowserRouter>
  )
}
