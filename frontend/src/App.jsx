import { useCallback, useEffect, useState } from 'react'
import { BrowserRouter, Route, Routes } from 'react-router-dom'
import Layout from './components/Layout'
import { MODULE_ROUTES } from './data/modules'
import AboutProject from './pages/AboutProject'
import EnvironmentalDataExplorer from './pages/EnvironmentalDataExplorer'
import OverviewDashboard from './pages/OverviewDashboard'
import PlannedModulePage from './pages/PlannedModulePage'
import SpeciesExplorer from './pages/SpeciesExplorer'
import {
  fetchDataSources,
  fetchHealth,
  fetchOverview,
  fetchSpecies,
} from './services/api'

const ACTIVE_SLUGS = new Set([
  'overview',
  'species-explorer',
  'environmental-data',
  'about',
])

export default function App() {
  const [health, setHealth] = useState(null)
  const [overview, setOverview] = useState(null)
  const [speciesData, setSpeciesData] = useState(null)
  const [dataSources, setDataSources] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  const loadAll = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const [h, ov, sp, ds] = await Promise.all([
        fetchHealth(),
        fetchOverview(),
        fetchSpecies(false),
        fetchDataSources(),
      ])
      setHealth(h)
      setOverview(ov)
      setSpeciesData(sp)
      setDataSources(ds)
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
                loading={loading}
                error={error}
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
            path="/environmental-data"
            element={<EnvironmentalDataExplorer dataSources={dataSources} />}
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
