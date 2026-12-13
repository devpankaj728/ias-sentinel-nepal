import { useEffect, useState } from 'react'
import { CircleMarker, MapContainer, Popup, TileLayer } from 'react-leaflet'
import { Satellite } from 'lucide-react'
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import IntegrityBanner from '../components/IntegrityBanner'
import { fetchSatelliteNdvi } from '../services/api'

export default function SatelliteMonitoring() {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    fetchSatelliteNdvi()
      .then(setData)
      .finally(() => setLoading(false))
  }, [])

  const rois = data?.rois || []
  const yearsSet = Array.from(new Set(rois.flatMap((r) => (r.series || []).map((s) => s.year)))).sort()
  const chartData = yearsSet.map((yr) => {
    const row = { year: yr }
    rois.forEach((r) => {
      const hit = (r.series || []).find((s) => s.year === yr)
      if (hit) row[r.name] = hit.ndvi_median
    })
    return row
  })

  const colors = ['#22c55e', '#f59e0b', '#38bdf8', '#e879f9', '#f87171']

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-[#ece9e1] flex items-center gap-2">
          <Satellite className="h-6 w-6 text-[#62b580]" />
          Satellite Vegetation Monitoring (Sentinel-2 L2A)
        </h1>
        <p className="text-sm text-[#9da89f] mt-1">
          Multi-year post-monsoon (Oct–Dec) Sentinel-2 NDVI monitoring across 5 protected-area &amp; corridor sentinel ROIs in Nepal.
        </p>
      </div>

      <IntegrityBanner
        title="Mandatory Remote Sensing Limitation"
        message={
          data?.mandatory_caveat ||
          'Satellite vegetation index (NDVI) changes do NOT identify specific invasive plant species and may reflect seasonal moisture, crop phenology, or canopy disturbance.'
        }
      />

      {loading && <div className="text-xs text-[#9da89f]">Loading Sentinel-2 NDVI monitoring scenes...</div>}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="rounded-lg border border-[#26332c] bg-[#161e1a] overflow-hidden h-80">
          <MapContainer center={[27.8, 84.5]} zoom={7} className="h-full w-full z-10">
            <TileLayer
              attribution="&copy; OpenStreetMap contributors"
              url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
            />
            {rois.map((roi, i) => (
              <CircleMarker
                key={roi.roi_id}
                center={[roi.center_lat, roi.center_lon]}
                radius={9}
                pathOptions={{ color: colors[i % colors.length], fillColor: colors[i % colors.length], fillOpacity: 0.75 }}
              >
                <Popup>
                  <div className="text-xs text-slate-900">
                    <strong>{roi.name}</strong><br />
                    Province: {roi.province}<br />
                    NDVI Δ: {roi.ndvi_change_latest_vs_earliest ?? 'N/A'}<br />
                    {roi.interpretation}
                  </div>
                </Popup>
              </CircleMarker>
            ))}
          </MapContainer>
        </div>

        <div className="rounded-lg border border-[#26332c] bg-[#161e1a] p-4">
          <h3 className="text-sm font-semibold text-[#ece9e1] mb-3">
            Post-Monsoon Median NDVI Comparison Across Monitoring ROIs
          </h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#24322a" />
                <XAxis dataKey="year" stroke="#9da89f" fontSize={11} />
                <YAxis stroke="#9da89f" fontSize={11} domain={[0, 1]} />
                <Tooltip contentStyle={{ backgroundColor: '#121815', border: '1px solid #2d3d33', fontSize: 12 }} />
                <Legend wrapperStyle={{ fontSize: 10 }} />
                {rois.map((r, i) => (
                  <Line key={r.roi_id} type="monotone" dataKey={r.name} stroke={colors[i % colors.length]} strokeWidth={2} />
                ))}
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <div className="space-y-3">
        {rois.map((roi) => (
          <div key={roi.roi_id} className="rounded-lg border border-[#26332c] bg-[#161e1a] p-4 text-xs space-y-2">
            <div className="flex flex-wrap justify-between gap-2">
              <div>
                <span className="text-sm font-semibold text-[#ece9e1]">{roi.name}</span>
                <span className="ml-2 text-[#8fa195]">({roi.province})</span>
              </div>
              <span className="rounded bg-[#1f2c24] px-2 py-0.5 text-[#8be0ac] border border-[#2d4537]">
                Latest vs Earliest ΔNDVI: {roi.ndvi_change_latest_vs_earliest !== null ? `${roi.ndvi_change_latest_vs_earliest >= 0 ? '+' : ''}${roi.ndvi_change_latest_vs_earliest}` : 'Insufficient scenes'}
              </span>
            </div>
            <div className="text-[#9da89f]">{roi.monitoring_context} — {roi.interpretation}</div>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-2 pt-1">
              {(roi.series || []).map((sc) => (
                <div key={sc.scene_id} className="rounded bg-[#121815] p-2 text-[11px]">
                  <div className="font-semibold text-[#ece9e1]">{sc.year} • Median NDVI {sc.ndvi_median}</div>
                  <div className="text-[#8fa195]">Scene: {sc.scene_id} (cloud {sc.cloud_cover_pct}%)</div>
                  <div className="text-[#cbd5ce]">Dense Veg (&gt;0.45): {sc.dense_veg_pct}% • IQR [{sc.ndvi_p25}, {sc.ndvi_p75}]</div>
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
