import { useEffect, useState } from 'react'
import { TrendingUp } from 'lucide-react'
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import IntegrityBanner from '../components/IntegrityBanner'
import SuitabilityMapViewer from '../components/SuitabilityMapViewer'
import { fetchClimateComparison, fetchClimateScenarios, fetchSuitabilityMap } from '../services/api'

export default function FutureScenarios() {
  const [speciesSlug, setSpeciesSlug] = useState('ageratina-adenophora')
  const [scenariosMeta, setScenariosMeta] = useState(null)
  const [scenarioKey, setScenarioKey] = useState('ssp370__2041-2070')
  const [mapMode, setMapMode] = useState('future')
  const [mapData, setMapData] = useState(null)
  const [comparison, setComparison] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    Promise.all([fetchClimateScenarios(), fetchClimateComparison()]).then(([sc, comp]) => {
      setScenariosMeta(sc)
      setComparison(comp)
      const list = sc?.future_scenarios || []
      if (list.length && !list.some((x) => x.scenario_key === scenarioKey)) {
        setScenarioKey(list[0].scenario_key)
      }
    })
  }, [])

  useEffect(() => {
    setLoading(true)
    fetchSuitabilityMap({ species_slug: speciesSlug, scenario_key: scenarioKey, mode: mapMode, stride: 5 })
      .then(setMapData)
      .finally(() => setLoading(false))
  }, [speciesSlug, scenarioKey, mapMode])

  const futureList = scenariosMeta?.future_scenarios || []
  const spEval = (comparison?.species_models || []).find((m) => m.slug === speciesSlug)
  const horizonChart = futureList.map((sc) => {
    const st = spEval?.scenario_stats?.[sc.scenario_key]
    return {
      label: `${sc.ssp.toUpperCase()} ${sc.period}`,
      deltaTemp: sc.mean_nepal_delta_temp_c,
      baselinePct: st?.pct_nepal_currently_suitable || 0,
      futurePct: st?.pct_nepal_future_suitable || 0,
    }
  })

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-[#ece9e1] flex items-center gap-2">
          <TrendingUp className="h-6 w-6 text-[#62b580]" />
          Future CMIP6 Climate Scenarios
        </h1>
        <p className="text-sm text-[#9da89f] mt-1">
          Dataset-backed CHELSA v2.1 CMIP6 multi-GCM ensemble projections (GFDL-ESM4, IPSL-CM6A-LR, MRI-ESM2-0) compared against 1981–2010 baseline.
        </p>
      </div>

      <IntegrityBanner
        title="Exploratory Scenario Caveat"
        message={scenariosMeta?.disclaimer || 'Future CMIP6 scenarios represent plausible climate pathways with inter-model uncertainty and are not deterministic forecasts.'}
      />

      <div className="rounded-lg border border-[#26332c] bg-[#161e1a] p-4 grid grid-cols-1 md:grid-cols-3 gap-4">
        <div>
          <label className="block text-[11px] text-[#8fa195] uppercase mb-1">Species</label>
          <select value={speciesSlug} onChange={(e) => setSpeciesSlug(e.target.value)} className="w-full rounded bg-[#0e1512] border border-[#2d3d33] px-3 py-2 text-xs text-[#ece9e1]">
            <option value="ageratina-adenophora">Banmara (Ageratina adenophora)</option>
            <option value="mikania-micrantha">Mikania (Mikania micrantha)</option>
            <option value="lantana-camara">Lantana (Lantana camara)</option>
          </select>
        </div>
        <div>
          <label className="block text-[11px] text-[#8fa195] uppercase mb-1">Backed Scenario &amp; Horizon</label>
          <select value={scenarioKey} onChange={(e) => setScenarioKey(e.target.value)} className="w-full rounded bg-[#0e1512] border border-[#2d3d33] px-3 py-2 text-xs text-[#ece9e1]">
            {futureList.map((sc) => (
              <option key={sc.scenario_key} value={sc.scenario_key}>
                {sc.ssp_label} — {sc.period} ({(sc.gcms_included || []).join(', ')})
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-[11px] text-[#8fa195] uppercase mb-1">Surface View</label>
          <select value={mapMode} onChange={(e) => setMapMode(e.target.value)} className="w-full rounded bg-[#0e1512] border border-[#2d3d33] px-3 py-2 text-xs text-[#ece9e1]">
            <option value="future">Projected Future Suitability</option>
            <option value="change">Suitability Delta (Future - Baseline)</option>
            <option value="uncertainty">Extrapolation &amp; Ensemble Uncertainty</option>
          </select>
        </div>
      </div>

      <SuitabilityMapViewer mapData={mapData} loading={loading} title={`CMIP6 Projection Surface — ${scenarioKey.replace('__', ' / ').toUpperCase()}`} />

      <div className="rounded-lg border border-[#26332c] bg-[#161e1a] p-4">
        <h3 className="text-sm font-semibold text-[#ece9e1] mb-3">
          Projected Suitability Trajectory Across All Available CMIP6 Pathways &amp; Periods
        </h3>
        <div className="h-64">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={horizonChart}>
              <CartesianGrid strokeDasharray="3 3" stroke="#24322a" />
              <XAxis dataKey="label" stroke="#9da89f" fontSize={10} angle={-18} textAnchor="end" height={55} />
              <YAxis stroke="#9da89f" fontSize={11} unit="%" />
              <Tooltip contentStyle={{ backgroundColor: '#121815', border: '1px solid #2d3d33', fontSize: 12 }} />
              <Legend wrapperStyle={{ fontSize: 11 }} />
              <Bar dataKey="baselinePct" name="Baseline Suitable %" fill="#475569" />
              <Bar dataKey="futurePct" name="Future Suitable %" fill="#22c55e" />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  )
}
