import { useEffect, useState } from 'react'
import { ShieldAlert } from 'lucide-react'
import IntegrityBanner from '../components/IntegrityBanner'
import { fetchClimateScenarios, fetchInvestigationPriorities } from '../services/api'

export default function InvestigationPriorities() {
  const [scenarios, setScenarios] = useState([])
  const [scenarioKey, setScenarioKey] = useState('ssp370__2041-2070')
  const [speciesSlug, setSpeciesSlug] = useState('')
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    fetchClimateScenarios().then((res) => setScenarios(res?.future_scenarios || [])).catch(() => {})
  }, [])

  useEffect(() => {
    setLoading(true)
    fetchInvestigationPriorities({
      scenario_key: scenarioKey,
      ...(speciesSlug ? { species_slug: speciesSlug } : {}),
    })
      .then(setData)
      .finally(() => setLoading(false))
  }, [scenarioKey, speciesSlug])

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-[#ece9e1] flex items-center gap-2">
          <ShieldAlert className="h-6 w-6 text-[#62b580]" />
          Field Investigation Priority Ranking
        </h1>
        <p className="text-sm text-[#9da89f] mt-1">
          Transparent multi-criteria field surveillance ranking combining experimental suitability, climate shift, protected-area proximity, monitoring gaps, and pending citizen reports.
        </p>
      </div>

      <IntegrityBanner
        title="Priority Index vs Invasion Probability"
        message={
          data?.terminology_note ||
          'Priority Index ranks field surveillance attention using transparent multi-criteria scores and is NOT an invasion probability.'
        }
      />

      <div className="rounded-lg border border-[#26332c] bg-[#161e1a] p-4 grid grid-cols-1 md:grid-cols-2 gap-4">
        <div>
          <label className="block text-[11px] text-[#8fa195] uppercase mb-1">Target Species Scope</label>
          <select value={speciesSlug} onChange={(e) => setSpeciesSlug(e.target.value)} className="w-full rounded bg-[#0e1512] border border-[#2d3d33] px-3 py-2 text-xs text-[#ece9e1]">
            <option value="">All 3 Target Invasive Species (Max Priority)</option>
            <option value="ageratina-adenophora">Banmara (Ageratina adenophora)</option>
            <option value="mikania-micrantha">Mikania (Mikania micrantha)</option>
            <option value="lantana-camara">Lantana (Lantana camara)</option>
          </select>
        </div>
        <div>
          <label className="block text-[11px] text-[#8fa195] uppercase mb-1">Scenario Horizon</label>
          <select value={scenarioKey} onChange={(e) => setScenarioKey(e.target.value)} className="w-full rounded bg-[#0e1512] border border-[#2d3d33] px-3 py-2 text-xs text-[#ece9e1]">
            {scenarios.map((sc) => (
              <option key={sc.scenario_key} value={sc.scenario_key}>{sc.ssp_label} ({sc.period})</option>
            ))}
          </select>
        </div>
      </div>

      {data?.criteria_weights && (
        <div className="rounded-lg border border-[#26332c] bg-[#161e1a] p-3 text-[11px] text-[#cbd5ce] flex flex-wrap gap-4">
          <span className="font-semibold text-[#8be0ac]">Scoring Weights (100 pts max):</span>
          <span>Suitability: {data.criteria_weights.experimental_suitability}</span>
          <span>Δ Suitability: {data.criteria_weights.future_suitability_increase}</span>
          <span>Protected Area Proximity: {data.criteria_weights.protected_area_proximity}</span>
          <span>Surveillance Gap: {data.criteria_weights.surveillance_coverage_gap}</span>
          <span>Pending Reports: {data.criteria_weights.pending_citizen_reports}</span>
          <span>Verified Records: {data.criteria_weights.verified_occurrence_presence}</span>
        </div>
      )}

      <div className="rounded-lg border border-[#26332c] bg-[#161e1a] overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-[#24322a] bg-[#121815] text-[10px] uppercase text-[#9da89f]">
            <tr>
              <th className="px-3 py-2">Rank</th>
              <th className="px-3 py-2">District</th>
              <th className="px-3 py-2">Priority Score</th>
              <th className="px-3 py-2">Lead Species</th>
              <th className="px-3 py-2">Verified / Pending</th>
              <th className="px-3 py-2">Nearest Protected Area</th>
              <th className="px-3 py-2">Uncertainty</th>
              <th className="px-3 py-2">Transparent Selection Rationale &amp; Additional Info Required</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#202a24]">
            {loading && (
              <tr><td colSpan={8} className="px-4 py-4 text-center text-[#9da89f]">Computing district investigation priorities...</td></tr>
            )}
            {(data?.priorities || []).map((row) => (
              <tr key={row.district} className="hover:bg-[#1a241f] align-top">
                <td className="px-3 py-2 font-mono text-[#9da89f]">#{row.rank}</td>
                <td className="px-3 py-2">
                  <div className="font-semibold text-[#ece9e1]">{row.district}</div>
                  <div className="text-[10px] text-[#8fa195]">{row.province}</div>
                </td>
                <td className="px-3 py-2">
                  <div className="font-semibold text-amber-300">{row.priority_score} / 100</div>
                  <div className="text-[10px] capitalize text-[#8fa195]">{row.priority_tier.replace(/_/g, ' ')}</div>
                </td>
                <td className="px-3 py-2 text-[#cbd5ce]">{row.lead_species}</td>
                <td className="px-3 py-2 text-[#cbd5ce]">
                  {row.verified_records_nearby} verified / {row.unverified_reports_pending} pending
                </td>
                <td className="px-3 py-2 text-[#9da89f]">
                  {row.nearest_protected_area ? `${row.nearest_protected_area} (${row.nearest_pa_distance_km} km)` : '—'}
                </td>
                <td className="px-3 py-2 text-[#9da89f]">{row.uncertainty_score} ({row.uncertainty_level})</td>
                <td className="px-3 py-2 text-[11px] text-[#cbd5ce] max-w-md space-y-1">
                  <div>{row.explanation}</div>
                  {row.additional_info_required && (
                    <div className="text-[10px] text-[#8be0ac]">
                      <strong>Required Info:</strong> {row.additional_info_required}
                    </div>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
