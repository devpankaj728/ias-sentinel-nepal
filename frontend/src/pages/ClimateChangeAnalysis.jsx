import { useEffect, useMemo, useState } from 'react'
import { Flame, Info, Layers, ShieldAlert } from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import IntegrityBanner from '../components/IntegrityBanner'
import SuitabilityMapViewer from '../components/SuitabilityMapViewer'
import {
  fetchClimateComparison,
  fetchClimateDistrictSummary,
  fetchClimateScenarios,
  fetchClimateVariables,
  fetchEnvironmentalTrends,
  fetchSuitabilityMap,
} from '../services/api'

const MAP_MODES = [
  { id: 'current', label: 'Current Suitability' },
  { id: 'future', label: 'Future Suitability' },
  { id: 'change', label: 'Suitability Change' },
  { id: 'newly_suitable', label: 'Newly Suitable Areas' },
  { id: 'decreasing', label: 'Decreasing Suitability' },
  { id: 'uncertainty', label: 'Uncertainty Surface' },
]

export default function ClimateChangeAnalysis({ speciesData }) {
  const targetSpecies = useMemo(
    () => (speciesData?.items || []).filter((s) => s.is_target_invasive),
    [speciesData]
  )

  const [selectedSpecies, setSelectedSpecies] = useState('ageratina-adenophora')
  const [scenariosMeta, setScenariosMeta] = useState(null)
  const [selectedSsp, setSelectedSsp] = useState('ssp370')
  const [selectedPeriod, setSelectedPeriod] = useState('2041-2070')
  const [mapMode, setMapMode] = useState('newly_suitable')

  const [mapData, setMapData] = useState(null)
  const [comparison, setComparison] = useState(null)
  const [districtSummary, setDistrictSummary] = useState(null)
  const [variablesDoc, setVariablesDoc] = useState(null)
  const [trendsData, setTrendsData] = useState(null)
  const [mapLoading, setMapLoading] = useState(true)
  const [error, setError] = useState(null)

  const scenarioKey = `${selectedSsp}__${selectedPeriod}`

  useEffect(() => {
    Promise.all([
      fetchClimateScenarios(),
      fetchClimateComparison(),
      fetchClimateVariables(),
      fetchEnvironmentalTrends(),
    ])
      .then(([sc, comp, varsDoc, tr]) => {
        setScenariosMeta(sc)
        setComparison(comp)
        setVariablesDoc(varsDoc)
        setTrendsData(tr)
        if (sc?.available_ssps?.length && !sc.available_ssps.includes(selectedSsp)) {
          setSelectedSsp(sc.available_ssps[0])
        }
        if (sc?.available_periods?.length && !sc.available_periods.includes(selectedPeriod)) {
          setSelectedPeriod(sc.available_periods[0])
        }
      })
      .catch((err) => setError(err?.message || 'Failed loading climate analysis metadata.'))
  }, [])

  useEffect(() => {
    let active = true
    setMapLoading(true)
    Promise.all([
      fetchSuitabilityMap({
        species_slug: selectedSpecies,
        scenario_key: scenarioKey,
        mode: mapMode,
        stride: 5,
      }),
      fetchClimateDistrictSummary({
        species_slug: selectedSpecies,
        scenario_key: scenarioKey,
      }),
    ])
      .then(([mRes, dRes]) => {
        if (!active) return
        setMapData(mRes)
        setDistrictSummary(dRes)
      })
      .catch((err) => {
        if (active) setError(err?.message || 'Suitability surface unavailable.')
      })
      .finally(() => {
        if (active) setMapLoading(false)
      })
    return () => {
      active = false
    }
  }, [selectedSpecies, scenarioKey, mapMode])

  const activeSpeciesEval = useMemo(
    () => (comparison?.species_models || []).find((m) => m.slug === selectedSpecies) || null,
    [comparison, selectedSpecies]
  )

  const speciesComparisonChart = useMemo(() => {
    return (comparison?.species_models || []).map((m) => {
      const sc = m.scenario_stats?.[scenarioKey]
      return {
        species: m.common_name.split('(')[0].trim(),
        currentPct: sc?.pct_nepal_currently_suitable ?? 0,
        futurePct: sc?.pct_nepal_future_suitable ?? 0,
        newlySuitablePct: sc?.pct_nepal_potentially_newly_suitable ?? 0,
        decreasingPct: sc?.pct_nepal_decreasing_suitability ?? 0,
      }
    })
  }, [comparison, scenarioKey])

  const topDistrictChart = useMemo(() => {
    const rows = [...(districtSummary?.districts || [])]
    rows.sort((a, b) => (b.future_suitability_mean || 0) - (a.future_suitability_mean || 0))
    return rows.slice(0, 10).map((d) => ({
      district: d.district,
      current: d.current_suitability_mean,
      future: d.future_suitability_mean,
      tempChange: d.projected_temp_change_c,
    }))
  }, [districtSummary])

  const scenarioComparisonRows = useMemo(() => {
    const scList = scenariosMeta?.future_scenarios || []
    return scList.map((sc) => {
      const spStat = activeSpeciesEval?.scenario_stats?.[sc.scenario_key]
      return {
        ...sc,
        spStat,
      }
    })
  }, [scenariosMeta, activeSpeciesEval])

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-[#ece9e1] flex items-center gap-2">
          <Flame className="h-6 w-6 text-[#62b580]" />
          Climate Change &amp; Habitat Suitability Analysis
        </h1>
        <p className="text-sm text-[#9da89f] mt-1">
          Explainable CMIP6 multi-GCM ensemble habitat suitability analysis investigating how climate change alters Nepal&apos;s environmental compatibility for Banmara, Mikania, and Lantana.
        </p>
      </div>

      <IntegrityBanner
        title="Mandatory Scientific Transparency"
        message={
          comparison?.disclaimer ||
          'Experimental habitat-suitability analysis based on available environmental and occurrence data. Results do not represent confirmed species presence or validated invasion probability.'
        }
      />

      {error && <IntegrityBanner title="Data Warning" message={error} />}

      {/* Controls: Species, Scenario (backed), Period (backed), Map Mode */}
      <div className="rounded-lg border border-[#26332c] bg-[#161e1a] p-4 space-y-4">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div>
            <label className="block text-[11px] uppercase tracking-wider text-[#8fa195] mb-1">
              Target Invasive Species
            </label>
            <select
              value={selectedSpecies}
              onChange={(e) => setSelectedSpecies(e.target.value)}
              className="w-full rounded bg-[#0e1512] border border-[#2d3d33] px-3 py-2 text-xs text-[#ece9e1]"
            >
              {(targetSpecies.length
                ? targetSpecies
                : [
                    { slug: 'ageratina-adenophora', common_name: 'Banmara (Ageratina adenophora)' },
                    { slug: 'mikania-micrantha', common_name: 'Mikania (Mikania micrantha)' },
                    { slug: 'lantana-camara', common_name: 'Lantana (Lantana camara)' },
                  ]
              ).map((sp) => (
                <option key={sp.slug} value={sp.slug}>
                  {sp.common_name}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-[11px] uppercase tracking-wider text-[#8fa195] mb-1">
              CMIP6 SSP Scenario (Dataset-Backed)
            </label>
            <select
              value={selectedSsp}
              onChange={(e) => setSelectedSsp(e.target.value)}
              className="w-full rounded bg-[#0e1512] border border-[#2d3d33] px-3 py-2 text-xs text-[#ece9e1]"
            >
              {(scenariosMeta?.available_ssps || ['ssp126', 'ssp370', 'ssp585']).map((ssp) => (
                <option key={ssp} value={ssp}>
                  {ssp.toUpperCase()} —{' '}
                  {ssp === 'ssp126'
                    ? 'Low Emissions (SSP1-2.6)'
                    : ssp === 'ssp370'
                    ? 'Medium-High (SSP3-7.0)'
                    : 'High Emissions (SSP5-8.5)'}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-[11px] uppercase tracking-wider text-[#8fa195] mb-1">
              Future Time Horizon (CHELSA CMIP6)
            </label>
            <select
              value={selectedPeriod}
              onChange={(e) => setSelectedPeriod(e.target.value)}
              className="w-full rounded bg-[#0e1512] border border-[#2d3d33] px-3 py-2 text-xs text-[#ece9e1]"
            >
              {(scenariosMeta?.available_periods || ['2011-2040', '2041-2070', '2071-2100']).map((per) => (
                <option key={per} value={per}>
                  {per} ({per === '2011-2040' ? 'Near-Future' : per === '2041-2070' ? 'Mid-Century' : 'Long-Term'})
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="flex flex-wrap gap-2 pt-1">
          {MAP_MODES.map((m) => (
            <button
              key={m.id}
              type="button"
              onClick={() => setMapMode(m.id)}
              className={`rounded px-3 py-1.5 text-xs font-medium transition border ${
                mapMode === m.id
                  ? 'bg-[#1f4d36] text-[#8be0ac] border-[#3d7c58]'
                  : 'bg-[#121815] text-[#9da89f] border-[#26332c] hover:text-[#ece9e1]'
              }`}
            >
              {m.label}
            </button>
          ))}
        </div>
      </div>

      {/* KPI Strip */}
      {mapData?.scenario_stats && (
        <div className="grid grid-cols-2 lg:grid-cols-5 gap-3">
          <div className="rounded-lg border border-[#26332c] bg-[#161e1a] p-3">
            <div className="text-[11px] text-[#8fa195]">Current Suitable Nepal %</div>
            <div className="text-xl font-semibold text-[#ece9e1] mt-1">
              {mapData.scenario_stats.pct_nepal_currently_suitable}%
            </div>
          </div>
          <div className="rounded-lg border border-[#26332c] bg-[#161e1a] p-3">
            <div className="text-[11px] text-[#8fa195]">Future Suitable ({selectedPeriod})</div>
            <div className="text-xl font-semibold text-[#8be0ac] mt-1">
              {mapData.scenario_stats.pct_nepal_future_suitable}%
            </div>
          </div>
          <div className="rounded-lg border border-amber-800/50 bg-[#1a1912] p-3">
            <div className="text-[11px] text-amber-300/80">Potentially Newly Suitable</div>
            <div className="text-xl font-semibold text-amber-300 mt-1">
              +{mapData.scenario_stats.pct_nepal_potentially_newly_suitable}%
            </div>
          </div>
          <div className="rounded-lg border border-sky-900/50 bg-[#131920] p-3">
            <div className="text-[11px] text-sky-300/80">Decreasing Suitability</div>
            <div className="text-xl font-semibold text-sky-300 mt-1">
              {mapData.scenario_stats.pct_nepal_decreasing_suitability}%
            </div>
          </div>
          <div className="rounded-lg border border-[#26332c] bg-[#161e1a] p-3">
            <div className="text-[11px] text-[#8fa195]">Projected Nepal ΔT / ΔP</div>
            <div className="text-lg font-semibold text-[#ece9e1] mt-1">
              {mapData.scenario_stats.mean_temp_change_c >= 0 ? '+' : ''}
              {mapData.scenario_stats.mean_temp_change_c} °C /{' '}
              {mapData.scenario_stats.mean_precip_change_pct >= 0 ? '+' : ''}
              {mapData.scenario_stats.mean_precip_change_pct}%
            </div>
          </div>
        </div>
      )}

      {/* Map Comparison */}
      <SuitabilityMapViewer
        mapData={mapData}
        loading={mapLoading}
        title={`${activeSpeciesEval?.common_name || selectedSpecies} — ${MAP_MODES.find((x) => x.id === mapMode)?.label} (${selectedSsp.toUpperCase()}, ${selectedPeriod})`}
      />

      {/* Charts Grid: Species Comparison + District Suitability + Feature Importance + Historical NASA POWER */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="rounded-lg border border-[#26332c] bg-[#161e1a] p-4">
          <h3 className="text-sm font-semibold text-[#ece9e1] mb-1">
            Species Comparison (% Nepal Land Area Crossing Threshold)
          </h3>
          <p className="text-[11px] text-[#8fa195] mb-3">
            Comparison for {selectedSsp.toUpperCase()} ({selectedPeriod}). Potentially newly suitable does not indicate confirmed colonization.
          </p>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={speciesComparisonChart}>
                <CartesianGrid strokeDasharray="3 3" stroke="#24322a" />
                <XAxis dataKey="species" stroke="#9da89f" fontSize={11} />
                <YAxis stroke="#9da89f" fontSize={11} unit="%" />
                <Tooltip contentStyle={{ backgroundColor: '#121815', border: '1px solid #2d3d33', fontSize: 12 }} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="currentPct" name="Baseline Suitable %" fill="#3b82f6" />
                <Bar dataKey="futurePct" name="Future Suitable %" fill="#22c55e" />
                <Bar dataKey="newlySuitablePct" name="Potentially Newly Suitable %" fill="#f59e0b" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-lg border border-[#26332c] bg-[#161e1a] p-4">
          <h3 className="text-sm font-semibold text-[#ece9e1] mb-1">
            Predictor Permutation Importance (Model Explainability)
          </h3>
          <p className="text-[11px] text-[#8fa195] mb-3">
            Relative drop in discrimination when permuting each CHELSA / Copernicus DEM / OSM covariate.
          </p>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={activeSpeciesEval?.feature_importance || []} layout="vertical" margin={{ left: 30 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#24322a" />
                <XAxis type="number" stroke="#9da89f" fontSize={11} unit="%" />
                <YAxis type="category" dataKey="label" stroke="#9da89f" fontSize={10} width={145} />
                <Tooltip contentStyle={{ backgroundColor: '#121815', border: '1px solid #2d3d33', fontSize: 12 }} />
                <Bar dataKey="importance_pct" name="Importance %" fill="#62b580" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-lg border border-[#26332c] bg-[#161e1a] p-4">
          <h3 className="text-sm font-semibold text-[#ece9e1] mb-1">
            Top Districts by Projected Suitability ({selectedSsp.toUpperCase()} {selectedPeriod})
          </h3>
          <p className="text-[11px] text-[#8fa195] mb-3">
            Districts with insufficient spatial coverage are excluded from rankings.
          </p>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={topDistrictChart}>
                <CartesianGrid strokeDasharray="3 3" stroke="#24322a" />
                <XAxis dataKey="district" stroke="#9da89f" fontSize={10} angle={-20} textAnchor="end" height={50} />
                <YAxis stroke="#9da89f" fontSize={11} domain={[0, 1]} />
                <Tooltip contentStyle={{ backgroundColor: '#121815', border: '1px solid #2d3d33', fontSize: 12 }} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="current" name="Baseline Mean" fill="#64748b" />
                <Bar dataKey="future" name="Future Mean" fill="#10b981" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-lg border border-[#26332c] bg-[#161e1a] p-4">
          <h3 className="text-sm font-semibold text-[#ece9e1] mb-1">
            Historical NASA POWER Temperature Anomaly (1990–2024) vs CMIP6 Horizon ΔT
          </h3>
          <p className="text-[11px] text-[#8fa195] mb-3">
            7-station Nepal composite historical anomaly (°C vs 1990–2005 mean) &amp; multi-GCM temperature projections.
          </p>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={(trendsData?.nasa_power?.annual_composite || []).slice(-18)}>
                <CartesianGrid strokeDasharray="3 3" stroke="#24322a" />
                <XAxis dataKey="year" stroke="#9da89f" fontSize={10} />
                <YAxis stroke="#9da89f" fontSize={11} unit="°C" />
                <Tooltip contentStyle={{ backgroundColor: '#121815', border: '1px solid #2d3d33', fontSize: 12 }} />
                <Bar dataKey="temp_anomaly_vs_1990_2005_c" name="Obs Temp Anomaly (°C)" fill="#e07a5f" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Scenario Comparison Matrix (Module 11) */}
      <div className="rounded-lg border border-[#26332c] bg-[#161e1a] p-4 overflow-x-auto">
        <div className="flex items-center gap-2 mb-3">
          <Layers className="h-4 w-4 text-[#62b580]" />
          <h3 className="text-sm font-semibold text-[#ece9e1]">
            Baseline vs CMIP6 Climate Scenario Matrix ({activeSpeciesEval?.scientific_name || selectedSpecies})
          </h3>
        </div>
        <table className="w-full text-left text-xs">
          <thead className="border-b border-[#24322a] bg-[#121815] text-[10px] uppercase text-[#9da89f]">
            <tr>
              <th className="px-3 py-2">SSP Pathway</th>
              <th className="px-3 py-2">Time Period</th>
              <th className="px-3 py-2">GCM Ensemble</th>
              <th className="px-3 py-2">Nepal ΔT / ΔPrecip</th>
              <th className="px-3 py-2">Future Suitable %</th>
              <th className="px-3 py-2">Potentially Newly Suitable</th>
              <th className="px-3 py-2">Decreasing %</th>
              <th className="px-3 py-2">GCM Temp Spread</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#202a24]">
            {scenarioComparisonRows.map((row) => (
              <tr key={row.scenario_key} className="hover:bg-[#1a241f]">
                <td className="px-3 py-2 font-medium text-[#ece9e1]">{row.ssp_label}</td>
                <td className="px-3 py-2 text-[#cbd5ce]">{row.period}</td>
                <td className="px-3 py-2 text-[#8fa195]">{(row.gcms_included || []).join(', ')}</td>
                <td className="px-3 py-2 text-[#ece9e1]">
                  +{row.mean_nepal_delta_temp_c} °C / {row.mean_nepal_delta_precip_pct >= 0 ? '+' : ''}
                  {row.mean_nepal_delta_precip_pct}%
                </td>
                <td className="px-3 py-2 text-[#8be0ac] font-medium">
                  {row.spStat ? `${row.spStat.pct_nepal_future_suitable}%` : '—'}
                </td>
                <td className="px-3 py-2 text-amber-300 font-medium">
                  {row.spStat ? `+${row.spStat.pct_nepal_potentially_newly_suitable}%` : '—'}
                </td>
                <td className="px-3 py-2 text-sky-300">
                  {row.spStat ? `${row.spStat.pct_nepal_decreasing_suitability}%` : '—'}
                </td>
                <td className="px-3 py-2 text-[#9da89f]">±{row.inter_gcm_temp_spread_c} °C</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Explainability, Spatial-CV Validation & Limitations */}
      {activeSpeciesEval && (
        <div className="rounded-lg border border-[#26332c] bg-[#161e1a] p-4 grid grid-cols-1 lg:grid-cols-2 gap-4 text-xs">
          <div className="space-y-2">
            <div className="flex items-center gap-2 font-semibold text-[#ece9e1]">
              <Info className="h-4 w-4 text-[#62b580]" />
              Model Method, Spatial Validation &amp; Provenance
            </div>
            <div className="grid grid-cols-2 gap-2 text-[11px]">
              <div className="rounded bg-[#121815] p-2">
                <div className="text-[#8fa195]">Architecture</div>
                <div className="text-[#ece9e1] mt-0.5">{activeSpeciesEval.model_architecture}</div>
              </div>
              <div className="rounded bg-[#121815] p-2">
                <div className="text-[#8fa195]">Spatial Block CV AUC / TSS</div>
                <div className="text-[#8be0ac] font-semibold mt-0.5">
                  AUC {activeSpeciesEval.spatial_cv_metrics?.auc} | TSS {activeSpeciesEval.spatial_cv_metrics?.max_tss}
                </div>
              </div>
              <div className="rounded bg-[#121815] p-2">
                <div className="text-[#8fa195]">Random 5-Fold AUC (vs Spatial)</div>
                <div className="text-[#cbd5ce] mt-0.5">
                  AUC {activeSpeciesEval.random_cv_metrics?.auc} (Omission: {activeSpeciesEval.spatial_cv_metrics?.omission_rate})
                </div>
              </div>
              <div className="rounded bg-[#121815] p-2">
                <div className="text-[#8fa195]">Thinned Nepal Presences / BG</div>
                <div className="text-[#ece9e1] mt-0.5">
                  {activeSpeciesEval.spatially_thinned_presence_cells} cells (raw {activeSpeciesEval.raw_nepal_verified_records}) / {activeSpeciesEval.background_cells_count} BG
                </div>
              </div>
            </div>
            <div className="text-[11px] text-[#8fa195]">
              Aligned Grid: {variablesDoc?.grid_crs} @ {variablesDoc?.resolution_deg}° (~2.7 km) | Model Version: sdm-v1.0-{activeSpeciesEval.slug}
            </div>
          </div>

          <div className="space-y-2">
            <div className="flex items-center gap-2 font-semibold text-amber-300">
              <ShieldAlert className="h-4 w-4" />
              Model Assumptions &amp; Limitations
            </div>
            <ul className="space-y-1 text-[11px] text-[#cbd5ce]">
              {(activeSpeciesEval.assumptions_and_limitations || []).map((lim, i) => (
                <li key={i}>• {lim}</li>
              ))}
            </ul>
          </div>
        </div>
      )}
    </div>
  )
}
