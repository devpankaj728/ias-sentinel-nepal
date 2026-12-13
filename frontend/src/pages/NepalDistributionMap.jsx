import { useCallback, useEffect, useMemo, useState } from 'react'
import L from 'leaflet'
import { GeoJSON, MapContainer, Marker, Popup, TileLayer } from 'react-leaflet'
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
import { ExternalLink, Filter, Layers, Map as MapIcon, ShieldAlert } from 'lucide-react'
import IntegrityBanner from '../components/IntegrityBanner'
import {
  fetchMapBoundaries,
  fetchMapDistricts,
  fetchMapObservations,
  fetchMapProtectedAreas,
  fetchMapStatistics,
} from '../services/api'

// Distinct non-mixed SVG marker icons for the 3 verification tiers
function createTierIcon(category) {
  if (category === 'verified') {
    return L.divIcon({
      className: 'ias-marker-verified',
      iconSize: [14, 14],
      iconAnchor: [7, 7],
      html: `<svg width="14" height="14" viewBox="0 0 14 14"><circle cx="7" cy="7" r="5.5" fill="#22c55e" stroke="#052e16" stroke-width="2"/></svg>`,
    })
  }
  if (category === 'ai_suggestion') {
    return L.divIcon({
      className: 'ias-marker-ai',
      iconSize: [16, 16],
      iconAnchor: [8, 8],
      html: `<svg width="16" height="16" viewBox="0 0 16 16"><polygon points="8,1 15,8 8,15 1,8" fill="#a855f7" stroke="#f3e8ff" stroke-width="1.5"/></svg>`,
    })
  }
  return L.divIcon({
    className: 'ias-marker-unverified',
    iconSize: [15, 15],
    iconAnchor: [7.5, 13],
    html: `<svg width="15" height="15" viewBox="0 0 15 15"><polygon points="7.5,1.5 14,13.5 1,13.5" fill="#f59e0b" stroke="#451a03" stroke-width="1.5"/></svg>`,
  })
}

const VERIFIED_ICON = createTierIcon('verified')
const UNVERIFIED_ICON = createTierIcon('unverified_report')
const AI_ICON = createTierIcon('ai_suggestion')

const CATEGORY_LABELS = {
  verified: 'Verified Observation',
  unverified_report: 'Unverified Report',
  ai_suggestion: 'AI Suggestion (Unconfirmed)',
}

export default function NepalDistributionMap({ speciesData }) {
  const [speciesFilter, setSpeciesFilter] = useState('')
  const [provinceFilter, setProvinceFilter] = useState('')
  const [districtFilter, setDistrictFilter] = useState('')
  const [dateFrom, setDateFrom] = useState('')
  const [dateTo, setDateTo] = useState('')
  const [categoryFilter, setCategoryFilter] = useState('')
  const [sourceFilter, setSourceFilter] = useState('')

  const [showProvinces, setShowProvinces] = useState(true)
  const [showDistricts, setShowDistricts] = useState(false)
  const [showProtectedAreas, setShowProtectedAreas] = useState(true)

  const [adm0, setAdm0] = useState(null)
  const [adm1, setAdm1] = useState(null)
  const [adm2, setAdm2] = useState(null)
  const [protectedAreas, setProtectedAreas] = useState(null)

  const [obsData, setObsData] = useState({ items: [], counts: { total: 0, verified: 0, unverified_report: 0, ai_suggestion: 0 } })
  const [stats, setStats] = useState(null)
  const [districtCoverage, setDistrictCoverage] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  // Load static boundary layers & overall statistics once
  useEffect(() => {
    let active = true
    Promise.all([
      fetchMapBoundaries('adm0'),
      fetchMapBoundaries('adm1'),
      fetchMapBoundaries('adm2'),
      fetchMapProtectedAreas(),
      fetchMapStatistics(),
      fetchMapDistricts(),
    ])
      .then(([g0, g1, g2, pa, st, dc]) => {
        if (!active) return
        setAdm0(g0)
        setAdm1(g1)
        setAdm2(g2)
        setProtectedAreas(pa)
        setStats(st)
        setDistrictCoverage(dc)
      })
      .catch((err) => {
        if (active) setError(err?.message || 'Failed loading Nepal GIS boundaries.')
      })
    return () => {
      active = false
    }
  }, [])

  const loadFilteredMarkers = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const params = {}
      if (speciesFilter) params.species_id = Number(speciesFilter)
      if (provinceFilter) params.province = provinceFilter
      if (districtFilter) params.district = districtFilter
      if (dateFrom) params.date_from = dateFrom
      if (dateTo) params.date_to = dateTo
      if (categoryFilter) params.verification_category = categoryFilter
      if (sourceFilter) params.source_type = sourceFilter

      const res = await fetchMapObservations(params)
      setObsData(res)
    } catch (err) {
      setError(err?.message || 'Failed loading filtered observations.')
    } finally {
      setLoading(false)
    }
  }, [speciesFilter, provinceFilter, districtFilter, dateFrom, dateTo, categoryFilter, sourceFilter])

  useEffect(() => {
    loadFilteredMarkers()
  }, [loadFilteredMarkers])

  const provinceNames = useMemo(
    () => [...new Set((adm1?.features || []).map((f) => f.properties.province_name))].sort(),
    [adm1]
  )
  const districtNames = useMemo(
    () => [...new Set((adm2?.features || []).map((f) => f.properties.district_name))].sort(),
    [adm2]
  )

  function clearFilters() {
    setSpeciesFilter('')
    setProvinceFilter('')
    setDistrictFilter('')
    setDateFrom('')
    setDateTo('')
    setCategoryFilter('')
    setSourceFilter('')
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-[#ece9e1] flex items-center gap-2">
            <MapIcon className="h-6 w-6 text-[#62b580]" />
            Nepal Distribution Map &amp; Field Monitoring
          </h1>
          <p className="text-sm text-[#9da89f] mt-1">
            Georeferenced occurrences across Nepal&apos;s 7 provinces, 75 districts, and protected areas — separating verified records, unverified citizen reports, and unconfirmed AI suggestions.
          </p>
        </div>

        {/* Distinct Map Legend */}
        <div className="flex flex-wrap items-center gap-3 rounded-lg border border-[#26332c] bg-[#161e1a] px-3.5 py-2 text-xs">
          <span className="inline-flex items-center gap-1.5 text-[#a5e6be]">
            <span className="inline-block h-3 w-3 rounded-full bg-[#22c55e] border border-[#052e16]" />
            Verified ({obsData.counts.verified})
          </span>
          <span className="inline-flex items-center gap-1.5 text-[#f2cf9b]">
            <span className="inline-block h-0 w-0 border-l-[6px] border-l-transparent border-r-[6px] border-r-transparent border-b-[11px] border-b-[#f59e0b]" />
            Unverified Report ({obsData.counts.unverified_report})
          </span>
          <span className="inline-flex items-center gap-1.5 text-[#d8b4fe]">
            <span className="inline-block h-2.5 w-2.5 rotate-45 bg-[#a855f7] border border-[#f3e8ff]" />
            AI Suggestion ({obsData.counts.ai_suggestion})
          </span>
        </div>
      </div>

      {/* Filters & Boundary Overlay Controls */}
      <section className="rounded-lg border border-[#26332c] bg-[#161e1a] p-4 space-y-3 text-xs">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="font-semibold text-[#ece9e1] flex items-center gap-1.5">
            <Filter className="h-3.5 w-3.5 text-[#62b580]" />
            Occurrence Filters ({obsData.counts.total} matching Nepal records)
          </span>
          <div className="flex flex-wrap items-center gap-3">
            <label className="inline-flex items-center gap-1.5 text-[#bcc5be]">
              <input
                type="checkbox"
                checked={showProvinces}
                onChange={(e) => setShowProvinces(e.target.checked)}
              />
              Provinces (ADM1)
            </label>
            <label className="inline-flex items-center gap-1.5 text-[#bcc5be]">
              <input
                type="checkbox"
                checked={showDistricts}
                onChange={(e) => setShowDistricts(e.target.checked)}
              />
              Districts (ADM2)
            </label>
            <label className="inline-flex items-center gap-1.5 text-[#9be7b9]">
              <input
                type="checkbox"
                checked={showProtectedAreas}
                onChange={(e) => setShowProtectedAreas(e.target.checked)}
              />
              Protected Areas
            </label>
            <button
              type="button"
              onClick={clearFilters}
              className="rounded border border-[#2c3831] bg-[#121815] px-2.5 py-1 text-[11px] text-[#d7dfd9] hover:border-[#4c9a68]"
            >
              Reset Filters
            </button>
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 lg:grid-cols-7 gap-2">
          <select
            aria-label="Filter by species"
            value={speciesFilter}
            onChange={(e) => setSpeciesFilter(e.target.value)}
            className="rounded border border-[#2c3831] bg-[#101512] px-2 py-1.5 text-[#ece9e1]"
          >
            <option value="">All Species</option>
            {(speciesData?.items || []).map((sp) => (
              <option key={sp.id} value={sp.id}>
                {sp.scientific_name}
              </option>
            ))}
          </select>

          <select
            aria-label="Filter by province"
            value={provinceFilter}
            onChange={(e) => setProvinceFilter(e.target.value)}
            className="rounded border border-[#2c3831] bg-[#101512] px-2 py-1.5 text-[#ece9e1]"
          >
            <option value="">All Provinces</option>
            {provinceNames.map((p) => (
              <option key={p} value={p}>
                {p}
              </option>
            ))}
          </select>

          <select
            aria-label="Filter by district"
            value={districtFilter}
            onChange={(e) => setDistrictFilter(e.target.value)}
            className="rounded border border-[#2c3831] bg-[#101512] px-2 py-1.5 text-[#ece9e1]"
          >
            <option value="">All Districts</option>
            {districtNames.map((d) => (
              <option key={d} value={d}>
                {d}
              </option>
            ))}
          </select>

          <select
            aria-label="Filter by verification status"
            value={categoryFilter}
            onChange={(e) => setCategoryFilter(e.target.value)}
            className="rounded border border-[#2c3831] bg-[#101512] px-2 py-1.5 text-[#ece9e1]"
          >
            <option value="">All Verification Tiers</option>
            <option value="verified">Verified Observations</option>
            <option value="unverified_report">Unverified Reports</option>
            <option value="ai_suggestion">AI Suggestions (Unconfirmed)</option>
          </select>

          <select
            aria-label="Filter by data source"
            value={sourceFilter}
            onChange={(e) => setSourceFilter(e.target.value)}
            className="rounded border border-[#2c3831] bg-[#101512] px-2 py-1.5 text-[#ece9e1]"
          >
            <option value="">All Sources</option>
            <option value="gbif">GBIF</option>
            <option value="inaturalist">iNaturalist</option>
            <option value="citizen_report">Citizen Report</option>
            <option value="citizen_report_verified">Verified Citizen Report</option>
            <option value="ai_identification">AI Identification</option>
          </select>

          <input
            type="date"
            aria-label="Observation date from"
            value={dateFrom}
            onChange={(e) => setDateFrom(e.target.value)}
            className="rounded border border-[#2c3831] bg-[#101512] px-2 py-1.5 text-[#ece9e1]"
          />
          <input
            type="date"
            aria-label="Observation date to"
            value={dateTo}
            onChange={(e) => setDateTo(e.target.value)}
            className="rounded border border-[#2c3831] bg-[#101512] px-2 py-1.5 text-[#ece9e1]"
          />
        </div>
      </section>

      {error && (
        <IntegrityBanner title="Map loading notice" message={error} />
      )}

      {/* Interactive Leaflet Map */}
      <section className="rounded-lg border border-[#26332c] bg-[#161e1a] overflow-hidden">
        <div className="h-[520px] w-full relative">
          <MapContainer
            center={[28.3949, 84.124]}
            zoom={7}
            minZoom={6}
            maxZoom={17}
            className="h-full w-full z-10"
          >
            <TileLayer
              attribution="&copy; OpenStreetMap contributors"
              url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
            />

            {adm0 && (
              <GeoJSON
                key="adm0"
                data={adm0}
                style={{ color: '#e6c38d', weight: 2, fillOpacity: 0 }}
              />
            )}

            {showProvinces && adm1 && (
              <GeoJSON
                key="adm1"
                data={adm1}
                style={{ color: '#62b580', weight: 1.5, fillOpacity: 0.04 }}
                onEachFeature={(feature, layer) => {
                  if (feature.properties?.province_name) {
                    layer.bindTooltip(`Province: ${feature.properties.province_name}`)
                  }
                }}
              />
            )}

            {showDistricts && adm2 && (
              <GeoJSON
                key="adm2"
                data={adm2}
                style={{ color: '#9da89f', weight: 0.8, dashArray: '3 3', fillOpacity: 0.02 }}
                onEachFeature={(feature, layer) => {
                  if (feature.properties?.district_name) {
                    layer.bindTooltip(`District: ${feature.properties.district_name}`)
                  }
                }}
              />
            )}

            {showProtectedAreas && protectedAreas && (
              <GeoJSON
                key="pa"
                data={protectedAreas}
                style={{ color: '#10b981', weight: 1.8, fillColor: '#059669', fillOpacity: 0.22 }}
                onEachFeature={(feature, layer) => {
                  const p = feature.properties || {}
                  layer.bindPopup(
                    `<div style="color:#111;font-size:12px"><strong>${p.name}</strong><br/>Category: ${p.category}<br/>Source: ${p.source}</div>`
                  )
                }}
              />
            )}

            {obsData.items.map((obs) => {
              const icon =
                obs.verification_category === 'verified'
                  ? VERIFIED_ICON
                  : obs.verification_category === 'ai_suggestion'
                    ? AI_ICON
                    : UNVERIFIED_ICON
              return (
                <Marker
                  key={obs.marker_id}
                  position={[obs.latitude, obs.longitude]}
                  icon={icon}
                >
                  <Popup maxWidth={300}>
                    <div className="text-xs text-[#1a221d] space-y-1.5">
                      <div>
                        <span className="inline-block rounded px-1.5 py-0.5 text-[10px] font-semibold bg-[#e6efe9] text-[#14432a]">
                          {CATEGORY_LABELS[obs.verification_category]}
                        </span>
                      </div>
                      <div>
                        <strong className="text-sm block">{obs.common_name}</strong>
                        <em className="text-[#4b5e52]">{obs.scientific_name}</em>
                      </div>
                      {obs.photo_url && (
                        <img
                          src={obs.photo_url}
                          alt={obs.scientific_name}
                          className="w-full max-h-36 object-cover rounded border border-gray-300"
                        />
                      )}
                      <div className="space-y-0.5 text-[11px]">
                        <div><strong>Record ID:</strong> {obs.record_id}</div>
                        <div><strong>Location:</strong> {obs.location_label}</div>
                        <div><strong>Coordinates:</strong> {obs.latitude}, {obs.longitude}</div>
                        <div><strong>Date:</strong> {obs.observed_at ? obs.observed_at.slice(0, 10) : 'Date unavailable'}</div>
                        <div><strong>Source:</strong> {obs.source} ({obs.verification_status})</div>
                        {obs.nearest_protected_area && (
                          <div>
                            <strong>Nearest Protected Area:</strong> {obs.nearest_protected_area.name} (
                            {obs.nearest_protected_area.inside_protected_area
                              ? 'Inside boundary'
                              : `${obs.nearest_protected_area.distance_km} km`})
                          </div>
                        )}
                        {obs.notes && <div><strong>Notes:</strong> {obs.notes}</div>}
                      </div>
                      {obs.source_url && (
                        <a
                          href={obs.source_url}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-1 text-[#166534] font-semibold underline"
                        >
                          View Source Record <ExternalLink className="h-3 w-3" />
                        </a>
                      )}
                    </div>
                  </Popup>
                </Marker>
              )
            })}
          </MapContainer>
          {loading && (
            <div className="absolute top-3 right-3 z-20 rounded bg-[#111614]/90 border border-[#2c3831] px-3 py-1.5 text-xs text-[#a5e6be]">
              Updating map records...
            </div>
          )}
        </div>
      </section>

      {/* Monitoring Dashboard Section G */}
      {stats && (
        <section className="space-y-5">
          <div className="flex items-center gap-2">
            <Layers className="h-5 w-5 text-[#62b580]" />
            <h2 className="text-lg font-semibold text-[#ece9e1]">
              Nepal Field Monitoring Dashboard
            </h2>
          </div>

          <IntegrityBanner
            title="Survey Effort & Observation Absence Warning"
            message={stats.survey_gap_disclaimer}
          />

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="rounded-lg border border-[#26332c] bg-[#171f1b] p-4">
              <p className="text-xs text-[#9da89f]">Verified Nepal Observations</p>
              <p className="mt-1.5 text-2xl font-semibold text-[#9be7b9]">
                {stats.counts.verified}
              </p>
            </div>
            <div className="rounded-lg border border-[#26332c] bg-[#171f1b] p-4">
              <p className="text-xs text-[#9da89f]">Unverified Citizen / Needs-ID</p>
              <p className="mt-1.5 text-2xl font-semibold text-[#f2cf9b]">
                {stats.counts.unverified_report}
              </p>
            </div>
            <div className="rounded-lg border border-[#26332c] bg-[#171f1b] p-4">
              <p className="text-xs text-[#9da89f]">District Coverage (ADM2)</p>
              <p className="mt-1.5 text-2xl font-semibold text-[#ece9e1]">
                {stats.district_summary.districts_with_observations} / {stats.district_summary.total_districts}
              </p>
              <p className="mt-1 text-[11px] text-[#e6c38d]">
                {stats.district_summary.districts_with_zero_observations} districts have 0 recorded observations
              </p>
            </div>
            <div className="rounded-lg border border-[#26332c] bg-[#171f1b] p-4">
              <p className="text-xs text-[#9da89f]">Protected Areas Within 15 km</p>
              <p className="mt-1.5 text-2xl font-semibold text-[#ece9e1]">
                {stats.protected_area_proximity.areas_with_records_within_15km}
              </p>
              <p className="mt-1 text-[11px] text-[#89968c]">
                {stats.protected_area_proximity.areas_with_inside_records} with records inside boundary
              </p>
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div className="rounded-lg border border-[#26332c] bg-[#161e1a] p-5">
              <h3 className="text-sm font-semibold text-[#ece9e1] mb-3">
                Nepal Species Distribution by Verification Category
              </h3>
              <div className="h-60 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={stats.species_distribution} margin={{ top: 8, right: 12, left: -12, bottom: 8 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#243029" />
                    <XAxis dataKey="scientific_name" tick={{ fill: '#9da89f', fontSize: 11 }} />
                    <YAxis allowDecimals={false} tick={{ fill: '#9da89f', fontSize: 11 }} />
                    <Tooltip
                      contentStyle={{ backgroundColor: '#111614', borderColor: '#2c3831', color: '#ece9e1', fontSize: '12px' }}
                    />
                    <Legend wrapperStyle={{ fontSize: '11px' }} />
                    <Bar dataKey="verified" name="Verified" stackId="a" fill="#22c55e" />
                    <Bar dataKey="unverified_report" name="Unverified" stackId="a" fill="#f59e0b" />
                    <Bar dataKey="ai_suggestion" name="AI Suggestion" stackId="a" fill="#a855f7" />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="rounded-lg border border-[#26332c] bg-[#161e1a] p-5">
              <h3 className="text-sm font-semibold text-[#ece9e1] mb-3">
                Observation Reporting Trends by Year
              </h3>
              <div className="h-60 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={stats.reporting_trends} margin={{ top: 8, right: 12, left: -12, bottom: 8 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#243029" />
                    <XAxis dataKey="year" tick={{ fill: '#9da89f', fontSize: 11 }} />
                    <YAxis allowDecimals={false} tick={{ fill: '#9da89f', fontSize: 11 }} />
                    <Tooltip
                      contentStyle={{ backgroundColor: '#111614', borderColor: '#2c3831', color: '#ece9e1', fontSize: '12px' }}
                    />
                    <Legend wrapperStyle={{ fontSize: '11px' }} />
                    <Bar dataKey="verified" name="Verified" stackId="a" fill="#4c9a68" />
                    <Bar dataKey="unverified_or_ai" name="Unverified / AI" stackId="a" fill="#d98a2b" />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          {/* Areas Without Sufficient Observations */}
          {districtCoverage && (
            <div className="rounded-lg border border-[#26332c] bg-[#161e1a] p-5 space-y-3 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-sm font-semibold text-[#ece9e1] flex items-center gap-1.5">
                  <ShieldAlert className="h-4 w-4 text-[#d98a2b]" />
                  District Survey Coverage &amp; Under-Observed Areas ({districtCoverage.total_districts_in_layer} ADM2 Districts)
                </h3>
                <span className="text-[#9da89f]">
                  {districtCoverage.districts_needing_survey} districts have sparse or zero observations
                </span>
              </div>
              <div className="grid grid-cols-2 sm:grid-cols-4 md:grid-cols-6 gap-2 max-h-64 overflow-y-auto pr-1">
                {districtCoverage.districts.map((d) => (
                  <div
                    key={d.district}
                    className={`rounded border px-2.5 py-1.5 ${
                      d.total === 0
                        ? 'border-[#4a3921] bg-[#1d1810] text-[#d9c095]'
                        : 'border-[#25352b] bg-[#121815] text-[#d7dfd9]'
                    }`}
                  >
                    <div className="font-semibold truncate">{d.district}</div>
                    <div className="text-[10px] opacity-80">
                      {d.total === 0 ? 'Insufficient data (0)' : `${d.total} obs (${d.species_count} spp.)`}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </section>
      )}
    </div>
  )
}
