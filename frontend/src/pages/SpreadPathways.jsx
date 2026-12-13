import { useEffect, useState } from 'react'
import { GeoJSON, MapContainer, TileLayer } from 'react-leaflet'
import { Leaf } from 'lucide-react'
import IntegrityBanner from '../components/IntegrityBanner'
import { fetchSpreadPathways } from '../services/api'

export default function SpreadPathways() {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    fetchSpreadPathways()
      .then(setData)
      .finally(() => setLoading(false))
  }, [])

  const corrGeo = data?.corridors_geojson
  const stats = data?.species_corridor_proximity || []

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-[#ece9e1] flex items-center gap-2">
          <Leaf className="h-6 w-6 text-[#62b580]" />
          Spread Pathway &amp; Corridor Analysis
        </h1>
        <p className="text-sm text-[#9da89f] mt-1">
          Natural Earth 10m major highways, named river corridors, and urban hubs evaluated against verified Nepal occurrence proximity.
        </p>
      </div>

      <IntegrityBanner
        title="Proximity vs Dispersal Proof Caveat"
        message={
          data?.disclaimer ||
          'Geographic proximity between plant records and roads, rivers, or settlements identifies monitoring corridors AND human observer sampling bias—it does NOT prove active dispersal pathways.'
        }
      />

      {loading && <div className="text-xs text-[#9da89f]">Loading Nepal transport and river monitoring corridors...</div>}

      <div className="rounded-lg border border-[#26332c] bg-[#161e1a] overflow-hidden h-96">
        <MapContainer center={[28.35, 84.15]} zoom={7} className="h-full w-full z-10">
          <TileLayer
            attribution="&copy; OpenStreetMap contributors"
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          />
          {corrGeo?.features?.length > 0 && (
            <GeoJSON
              data={corrGeo}
              style={(feat) => {
                const ct = feat?.properties?.corridor_type
                if (ct === 'river') return { color: '#38bdf8', weight: 1.6, opacity: 0.75 }
                if (ct === 'road') return { color: '#f59e0b', weight: 1.6, opacity: 0.8 }
                return { color: '#22c55e', weight: 1 }
              }}
              pointToLayer={(_feat, latlng) => window.L ? window.L.circleMarker(latlng, { radius: 3.5, color: '#22c55e', fillOpacity: 0.85 }) : undefined}
              onEachFeature={(feat, layer) => {
                const p = feat.properties || {}
                layer.bindPopup(`<div style="color:#111;font-size:12px"><strong>${p.name}</strong><br/>Type: ${p.corridor_type}</div>`)
              }}
            />
          )}
        </MapContainer>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
        <div className="rounded-lg border border-[#26332c] bg-[#161e1a] p-3">
          <div className="text-[#8fa195]">Nepal Grid Background Median Road Distance</div>
          <div className="text-lg font-semibold text-amber-300 mt-1">
            {data?.nepal_grid_background_median_road_km ?? 'N/A'} km
          </div>
        </div>
        <div className="rounded-lg border border-[#26332c] bg-[#161e1a] p-3">
          <div className="text-[#8fa195]">Nepal Grid Background Median River Distance</div>
          <div className="text-lg font-semibold text-sky-300 mt-1">
            {data?.nepal_grid_background_median_river_km ?? 'N/A'} km
          </div>
        </div>
      </div>

      <div className="rounded-lg border border-[#26332c] bg-[#161e1a] overflow-x-auto">
        <div className="px-4 py-3 border-b border-[#24322a] text-sm font-semibold text-[#ece9e1]">
          Verified Occurrence Corridor Proximity vs National Grid Background
        </div>
        <table className="w-full text-left text-xs">
          <thead className="bg-[#121815] text-[10px] uppercase text-[#9da89f]">
            <tr>
              <th className="px-4 py-2">Target Species</th>
              <th className="px-4 py-2">Nepal Verified Obs</th>
              <th className="px-4 py-2">Within 5 km of Highway</th>
              <th className="px-4 py-2">Median Highway Dist</th>
              <th className="px-4 py-2">Within 5 km of River</th>
              <th className="px-4 py-2">Median River Dist</th>
              <th className="px-4 py-2">Median Settlement Dist</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#202a24]">
            {stats.map((row) => (
              <tr key={row.slug} className="hover:bg-[#1a241f]">
                <td className="px-4 py-2 font-medium text-[#ece9e1]">{row.common_name}</td>
                <td className="px-4 py-2 text-[#cbd5ce]">{row.nepal_verified_count}</td>
                <td className="px-4 py-2 text-amber-300 font-medium">{row.within_5km_of_major_road_pct}%</td>
                <td className="px-4 py-2 text-[#cbd5ce]">{row.median_road_distance_km} km</td>
                <td className="px-4 py-2 text-sky-300 font-medium">{row.within_5km_of_named_river_pct}%</td>
                <td className="px-4 py-2 text-[#cbd5ce]">{row.median_river_distance_km} km</td>
                <td className="px-4 py-2 text-[#9da89f]">{row.median_town_distance_km} km</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
