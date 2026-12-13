import { useEffect, useState } from 'react'
import { GeoJSON, MapContainer, TileLayer } from 'react-leaflet'
import { Mountain } from 'lucide-react'
import IntegrityBanner from '../components/IntegrityBanner'
import { fetchMapProtectedAreas, fetchProtectedAreasMonitoring } from '../services/api'

export default function ProtectedAreaMonitoring() {
  const [monitoring, setMonitoring] = useState(null)
  const [paGeojson, setPaGeojson] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  useEffect(() => {
    let active = true
    Promise.all([fetchProtectedAreasMonitoring(), fetchMapProtectedAreas()])
      .then(([mon, geo]) => {
        if (!active) return
        setMonitoring(mon)
        setPaGeojson(geo)
      })
      .catch((err) => {
        if (active) setError(err?.message || 'Failed loading protected-area monitoring.')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [])

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-[#ece9e1] flex items-center gap-2">
          <Mountain className="h-6 w-6 text-[#62b580]" />
          Protected Area Monitoring
        </h1>
        <p className="text-sm text-[#9da89f] mt-1">
          Spatial boundary proximity analysis across Nepal&apos;s national parks, conservation areas, and wildlife reserves (OpenStreetMap ODbL boundaries).
        </p>
      </div>

      <IntegrityBanner
        title="Ecological Interpretation Safeguard"
        message={
          monitoring?.scientific_disclaimer ||
          'Observations near or inside a protected-area boundary indicate spatial proximity requiring monitoring and do NOT prove ecological damage.'
        }
      />

      {error && <IntegrityBanner title="Data loading notice" message={error} />}

      {paGeojson && (
        <div className="rounded-lg border border-[#26332c] bg-[#161e1a] overflow-hidden h-80">
          <MapContainer center={[28.3949, 84.124]} zoom={7} className="h-full w-full z-10">
            <TileLayer
              attribution="&copy; OpenStreetMap contributors"
              url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
            />
            <GeoJSON
              data={paGeojson}
              style={{ color: '#10b981', weight: 2, fillColor: '#059669', fillOpacity: 0.25 }}
              onEachFeature={(feature, layer) => {
                const p = feature.properties || {}
                layer.bindPopup(
                  `<div style="color:#111;font-size:12px"><strong>${p.name}</strong><br/>Category: ${p.category}<br/>IUCN: ${p.iucn_level || 'N/A'}</div>`
                )
              }}
            />
          </MapContainer>
        </div>
      )}

      <div className="rounded-lg border border-[#26332c] bg-[#161e1a] overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-[#24322a] bg-[#121815] text-[#9da89f] uppercase text-[10px]">
            <tr>
              <th className="px-4 py-3">Protected Area</th>
              <th className="px-4 py-3">Category</th>
              <th className="px-4 py-3">Inside Boundary</th>
              <th className="px-4 py-3">Within 5 km</th>
              <th className="px-4 py-3">Within 15 km</th>
              <th className="px-4 py-3">Nearest Record</th>
              <th className="px-4 py-3">Observed Species (&le; 15 km)</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#202a24]">
            {loading && (
              <tr>
                <td colSpan={7} className="px-4 py-6 text-center text-[#9da89f]">
                  Computing protected-area boundary distances...
                </td>
              </tr>
            )}
            {(monitoring?.protected_areas || []).map((pa) => (
              <tr key={pa.name} className="hover:bg-[#1a241f]">
                <td className="px-4 py-3 font-semibold text-[#ece9e1]">{pa.name}</td>
                <td className="px-4 py-3 text-[#9be7b9]">{pa.category}</td>
                <td className="px-4 py-3 font-semibold text-[#f2cf9b]">{pa.inside_boundary_count}</td>
                <td className="px-4 py-3 text-[#ece9e1]">{pa.within_5km_count}</td>
                <td className="px-4 py-3 text-[#ece9e1]">{pa.within_15km_count}</td>
                <td className="px-4 py-3 text-[#bcc5be]">
                  {pa.nearest_observation_km !== null ? `${pa.nearest_observation_km} km` : 'Data unavailable'}
                </td>
                <td className="px-4 py-3 italic text-[#b8a88a]">
                  {pa.species_within_15km.length > 0 ? pa.species_within_15km.join(', ') : 'None recorded'}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
