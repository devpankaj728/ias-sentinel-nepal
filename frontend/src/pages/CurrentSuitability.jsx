import { useEffect, useState } from 'react'
import { Layers } from 'lucide-react'
import IntegrityBanner from '../components/IntegrityBanner'
import SuitabilityMapViewer from '../components/SuitabilityMapViewer'
import { fetchClimateComparison, fetchClimateDistrictSummary, fetchSuitabilityMap } from '../services/api'

export default function CurrentSuitability({ speciesData }) {
  const [speciesSlug, setSpeciesSlug] = useState('ageratina-adenophora')
  const [mapData, setMapData] = useState(null)
  const [comp, setComp] = useState(null)
  const [districts, setDistricts] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    setLoading(true)
    Promise.all([
      fetchSuitabilityMap({ species_slug: speciesSlug, scenario_key: 'ssp370__2041-2070', mode: 'current', stride: 5 }),
      fetchClimateComparison(speciesSlug),
      fetchClimateDistrictSummary({ species_slug: speciesSlug, scenario_key: 'ssp370__2041-2070' }),
    ])
      .then(([m, c, d]) => {
        setMapData(m)
        setComp(c)
        setDistricts(d)
      })
      .finally(() => setLoading(false))
  }, [speciesSlug])

  const spModel = comp?.species_models?.[0]
  const topDistricts = [...(districts?.districts || [])]
    .sort((a, b) => (b.current_suitability_mean || 0) - (a.current_suitability_mean || 0))
    .slice(0, 15)

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-[#ece9e1] flex items-center gap-2">
            <Layers className="h-6 w-6 text-[#62b580]" />
            Current Habitat Suitability (1981–2010 Baseline)
          </h1>
          <p className="text-sm text-[#9da89f] mt-1">
            Baseline CHELSA v2.1 + Copernicus DEM environmental suitability using verified Nepal records and spatially thinned background sampling.
          </p>
        </div>
        <select
          value={speciesSlug}
          onChange={(e) => setSpeciesSlug(e.target.value)}
          className="rounded bg-[#0e1512] border border-[#2d3d33] px-3 py-2 text-xs text-[#ece9e1]"
        >
          {(speciesData?.items || []).filter((s) => s.is_target_invasive).map((sp) => (
            <option key={sp.slug} value={sp.slug}>{sp.common_name}</option>
          ))}
        </select>
      </div>

      <IntegrityBanner
        title="Suitability vs Confirmed Occurrence"
        message={comp?.disclaimer || 'Experimental habitat-suitability analysis based on available environmental and occurrence data. Results do not represent confirmed species presence or validated invasion probability.'}
      />

      <SuitabilityMapViewer
        mapData={mapData}
        loading={loading}
        title={`Current Experimental Suitability — ${spModel?.common_name || speciesSlug}`}
      />

      {spModel && (
        <div className="grid grid-cols-1 md:grid-cols-4 gap-3 text-xs">
          <div className="rounded-lg border border-[#26332c] bg-[#161e1a] p-3">
            <div className="text-[#8fa195]">Spatial Block CV AUC</div>
            <div className="text-lg font-semibold text-[#8be0ac] mt-1">{spModel.spatial_cv_metrics?.auc}</div>
          </div>
          <div className="rounded-lg border border-[#26332c] bg-[#161e1a] p-3">
            <div className="text-[#8fa195]">Max TSS / Threshold</div>
            <div className="text-lg font-semibold text-[#ece9e1] mt-1">
              {spModel.spatial_cv_metrics?.max_tss} @ {spModel.suitability_threshold}
            </div>
          </div>
          <div className="rounded-lg border border-[#26332c] bg-[#161e1a] p-3">
            <div className="text-[#8fa195]">Thinned Presence Cells</div>
            <div className="text-lg font-semibold text-[#ece9e1] mt-1">
              {spModel.spatially_thinned_presence_cells} / {spModel.raw_nepal_verified_records} raw
            </div>
          </div>
          <div className="rounded-lg border border-[#26332c] bg-[#161e1a] p-3">
            <div className="text-[#8fa195]">Baseline Mean Uncertainty</div>
            <div className="text-lg font-semibold text-amber-300 mt-1">{spModel.mean_baseline_uncertainty}</div>
          </div>
        </div>
      )}

      <div className="rounded-lg border border-[#26332c] bg-[#161e1a] overflow-x-auto">
        <div className="px-4 py-3 border-b border-[#24322a] text-sm font-semibold text-[#ece9e1]">
          Top Ranked Districts by Current Baseline Suitability
        </div>
        <table className="w-full text-left text-xs">
          <thead className="bg-[#121815] text-[10px] uppercase text-[#9da89f]">
            <tr>
              <th className="px-4 py-2">District</th>
              <th className="px-4 py-2">Province</th>
              <th className="px-4 py-2">Mean Suitability</th>
              <th className="px-4 py-2">Category</th>
              <th className="px-4 py-2">Mean Elevation</th>
              <th className="px-4 py-2">Baseline Temp / Precip</th>
              <th className="px-4 py-2">Uncertainty</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#202a24]">
            {topDistricts.map((d) => (
              <tr key={d.district} className="hover:bg-[#1a241f]">
                <td className="px-4 py-2 font-medium text-[#ece9e1]">{d.district}</td>
                <td className="px-4 py-2 text-[#9da89f]">{d.province}</td>
                <td className="px-4 py-2 text-[#8be0ac] font-medium">{d.current_suitability_mean}</td>
                <td className="px-4 py-2 capitalize text-[#cbd5ce]">{d.current_category}</td>
                <td className="px-4 py-2 text-[#9da89f]">{d.mean_elevation_m} m</td>
                <td className="px-4 py-2 text-[#cbd5ce]">{d.baseline_mean_temp_c}°C / {d.baseline_annual_precip_mm} mm</td>
                <td className="px-4 py-2 text-[#9da89f]">{d.uncertainty_score} ({d.uncertainty_level})</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
