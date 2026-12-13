import { useEffect, useState } from 'react'
import { Compass } from 'lucide-react'
import IntegrityBanner from '../components/IntegrityBanner'
import SuitabilityMapViewer from '../components/SuitabilityMapViewer'
import { fetchClimateScenarios, fetchNewlySuitableAreas, fetchSuitabilityMap } from '../services/api'

export default function NewlySuitableAreas() {
  const [speciesSlug, setSpeciesSlug] = useState('ageratina-adenophora')
  const [scenarioKey, setScenarioKey] = useState('ssp370__2041-2070')
  const [scenariosMeta, setScenariosMeta] = useState(null)
  const [newlyData, setNewlyData] = useState(null)
  const [mapData, setMapData] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    fetchClimateScenarios().then(setScenariosMeta).catch(() => {})
  }, [])

  useEffect(() => {
    setLoading(true)
    Promise.all([
      fetchNewlySuitableAreas({ species_slug: speciesSlug, scenario_key: scenarioKey }),
      fetchSuitabilityMap({ species_slug: speciesSlug, scenario_key: scenarioKey, mode: 'newly_suitable', stride: 5 }),
    ])
      .then(([nRes, mRes]) => {
        setNewlyData(nRes)
        setMapData(mRes)
      })
      .finally(() => setLoading(false))
  }, [speciesSlug, scenarioKey])

  const futureList = scenariosMeta?.future_scenarios || []
  const ranked = newlyData?.ranked_districts || []
  const insufficient = newlyData?.insufficient_data_districts || []

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-[#ece9e1] flex items-center gap-2">
          <Compass className="h-6 w-6 text-amber-400" />
          Potentially Newly Suitable Areas
        </h1>
        <p className="text-sm text-[#9da89f] mt-1">
          District-level shifts crossing the experimental suitability threshold compared to 1981–2010 baseline.
        </p>
      </div>

      <IntegrityBanner
        title="Terminology Requirement"
        message={
          newlyData?.terminology_label
            ? `${newlyData.terminology_label}. ${newlyData.disclaimer}`
            : 'Potentially newly suitable area under the selected climate scenario. Results do not represent confirmed species presence or future invasion.'
        }
      />

      <div className="rounded-lg border border-[#26332c] bg-[#161e1a] p-4 grid grid-cols-1 md:grid-cols-2 gap-4">
        <div>
          <label className="block text-[11px] text-[#8fa195] uppercase mb-1">Target Species</label>
          <select value={speciesSlug} onChange={(e) => setSpeciesSlug(e.target.value)} className="w-full rounded bg-[#0e1512] border border-[#2d3d33] px-3 py-2 text-xs text-[#ece9e1]">
            <option value="ageratina-adenophora">Banmara (Ageratina adenophora)</option>
            <option value="mikania-micrantha">Mikania (Mikania micrantha)</option>
            <option value="lantana-camara">Lantana (Lantana camara)</option>
          </select>
        </div>
        <div>
          <label className="block text-[11px] text-[#8fa195] uppercase mb-1">CMIP6 Scenario &amp; Period</label>
          <select value={scenarioKey} onChange={(e) => setScenarioKey(e.target.value)} className="w-full rounded bg-[#0e1512] border border-[#2d3d33] px-3 py-2 text-xs text-[#ece9e1]">
            {futureList.map((sc) => (
              <option key={sc.scenario_key} value={sc.scenario_key}>
                {sc.ssp_label} ({sc.period})
              </option>
            ))}
          </select>
        </div>
      </div>

      <SuitabilityMapViewer mapData={mapData} loading={loading} title="Suitability Transition Classes Across Nepal" />

      <div className="rounded-lg border border-[#26332c] bg-[#161e1a] overflow-x-auto">
        <div className="px-4 py-3 border-b border-[#24322a] text-sm font-semibold text-[#ece9e1]">
          Districts Ranked by Share of Potentially Newly Suitable Area ({ranked.length} sufficient districts)
        </div>
        <table className="w-full text-left text-xs">
          <thead className="bg-[#121815] text-[10px] uppercase text-[#9da89f]">
            <tr>
              <th className="px-3 py-2">District</th>
              <th className="px-3 py-2">Province</th>
              <th className="px-3 py-2">Baseline Cat.</th>
              <th className="px-3 py-2">Future Cat.</th>
              <th className="px-3 py-2">Direction</th>
              <th className="px-3 py-2">Newly Suitable Area %</th>
              <th className="px-3 py-2">Climate Driver (ΔT / ΔP)</th>
              <th className="px-3 py-2">Uncertainty</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#202a24]">
            {ranked.slice(0, 30).map((d) => (
              <tr key={d.district} className="hover:bg-[#1a241f]">
                <td className="px-3 py-2 font-medium text-[#ece9e1]">{d.district}</td>
                <td className="px-3 py-2 text-[#9da89f]">{d.province}</td>
                <td className="px-3 py-2 capitalize text-[#cbd5ce]">{d.current_category} ({d.current_suitability_mean})</td>
                <td className="px-3 py-2 capitalize text-[#8be0ac]">{d.future_category} ({d.future_suitability_mean})</td>
                <td className="px-3 py-2 text-xs text-amber-300">{d.change_direction?.replace(/_/g, ' ')}</td>
                <td className="px-3 py-2 font-semibold text-amber-300">{d.pct_potentially_newly_suitable}%</td>
                <td className="px-3 py-2 text-[#cbd5ce]">+{d.projected_temp_change_c}°C / {d.projected_precip_change_pct >= 0 ? '+' : ''}{d.projected_precip_change_pct}%</td>
                <td className="px-3 py-2 text-[#9da89f]">{d.uncertainty_score} ({d.uncertainty_level})</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {insufficient.length > 0 && (
        <div className="rounded-lg border border-[#26332c] bg-[#161e1a] p-4 text-xs">
          <div className="font-semibold text-[#cbd5ce] mb-1">
            Districts Excluded Due to Insufficient Grid Data ({insufficient.length})
          </div>
          <div className="text-[#8fa195]">
            {insufficient.map((d) => `${d.district} (${d.province})`).join(', ')}
          </div>
        </div>
      )}
    </div>
  )
}
