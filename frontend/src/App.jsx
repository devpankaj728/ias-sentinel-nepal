import { useCallback, useEffect, useState } from 'react'
import { BrowserRouter, Route, Routes } from 'react-router-dom'
import Layout from './components/Layout'
import { MODULE_ROUTES } from './data/modules'
import AboutProject from './pages/AboutProject'
import CitizenReporting from './pages/CitizenReporting'
import EnvironmentalDataExplorer from './pages/EnvironmentalDataExplorer'
import NepalDistributionMap from './pages/NepalDistributionMap'
import OverviewDashboard from './pages/OverviewDashboard'
import PlannedModulePage from './pages/PlannedModulePage'
import PlantIdentification from './pages/PlantIdentification'
import ProtectedAreaMonitoring from './pages/ProtectedAreaMonitoring'
import SpeciesExplorer from './pages/SpeciesExplorer'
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
  'distribution-map',
  'protected-areas',
  'citizen-reporting',
  'environmental-data',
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
