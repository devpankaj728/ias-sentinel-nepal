import { useEffect, useState } from 'react'
import { GeoJSON, ImageOverlay, MapContainer, TileLayer } from 'react-leaflet'
import IntegrityBanner from './IntegrityBanner'
import { fetchMapBoundaries } from '../services/api'

export default function SuitabilityMapViewer({
  mapData,
  loading,
  heightClass = 'h-[430px]',
  title = 'Experimental Habitat Suitability Surface',
}) {
  const [adm2Geo, setAdm2Geo] = useState(null)

  useEffect(() => {
    let active = true
    fetchMapBoundaries('adm2')
      .then((geo) => {
        if (active) setAdm2Geo(geo)
      })
      .catch(() => {})
    return () => {
      active = false
    }
  }, [])

  const distLookup = mapData?.district_values || {}

  return (
    <div className="space-y-3">
      {mapData?.warnings?.length > 0 && (
        <div className="rounded-lg border border-amber-800/60 bg-amber-950/30 p-3 text-xs text-amber-200 space-y-1">
          <div className="font-semibold text-amber-300">
            Scientific Transparency &amp; Uncertainty Notices
          </div>
          {mapData.warnings.map((w, i) => (
            <div key={i}>• {w}</div>
          ))}
        </div>
      )}

      <div className="rounded-lg border border-[#26332c] bg-[#161e1a] p-3">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
          <div>
            <h3 className="text-sm font-semibold text-[#ece9e1]">{title}</h3>
            <p className="text-[11px] text-[#8fa195]">
              {mapData?.legend || 'Select species, scenario, and horizon to inspect suitability surface.'}
            </p>
          </div>
          {mapData?.species && (
            <div className="flex flex-wrap gap-2 text-[11px]">
              <span className="rounded bg-[#1f2c24] px-2 py-0.5 text-[#8be0ac] border border-[#2d4537]">
                Threshold: {mapData.species.threshold}
              </span>
              <span className="rounded bg-[#1f2c24] px-2 py-0.5 text-[#cbd5ce] border border-[#2d4537]">
                Spatial CV AUC: {mapData.species.spatial_cv_metrics?.auc} ({mapData.species.validation_quality})
              </span>
            </div>
          )}
        </div>

        <div className={`relative rounded border border-[#24322a] overflow-hidden ${heightClass}`}>
          {loading && (
            <div className="absolute inset-0 z-20 flex items-center justify-center bg-[#0e1512]/70 text-xs text-[#ece9e1]">
              Rendering spatial raster surface...
            </div>
          )}
          <MapContainer center={[28.35, 84.15]} zoom={7} className="h-full w-full z-10">
            <TileLayer
              attribution="&copy; OpenStreetMap contributors"
              url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
            />
            {mapData?.raster_png_data_uri && mapData?.bounds && (
              <ImageOverlay
                key={`${mapData.species?.slug}-${mapData.scenario_key}-${mapData.mode}`}
                url={mapData.raster_png_data_uri}
                bounds={mapData.bounds}
                opacity={0.84}
              />
            )}
            {adm2Geo && (
              <GeoJSON
                key={`adm2-${mapData?.species?.slug}-${mapData?.scenario_key}-${mapData?.mode}`}
                data={adm2Geo}
                style={{
                  color: '#cbd5ce',
                  weight: 0.75,
                  fillColor: '#000000',
                  fillOpacity: 0.01,
                }}
                onEachFeature={(feature, layer) => {
                  const p = feature.properties || {}
                  const dName = p.district_name || p.district || p.DISTRICT || p.NAME_2 || 'District'
                  const info = distLookup[dName.toLowerCase()]
                  let html = `<div style="color:#111;font-size:12px;min-width:190px"><strong>${dName} District</strong><br/>Province: ${p.province_name || p.province || info?.province || 'Nepal'}`
                  if (!info || !info.data_sufficient) {
                    html += `<br/><span style="color:#b45309">Insufficient data at grid scale</span>`
                  } else {
                    html += `<br/>Current suitability: <strong>${info.current_suitability_mean}</strong> (${info.current_category})`
                    if (info.future_suitability_mean !== undefined) {
                      html += `<br/>Future suitability: <strong>${info.future_suitability_mean}</strong> (${info.future_category})`
                      html += `<br/>Change: <strong>${info.mean_change >= 0 ? '+' : ''}${info.mean_change}</strong>`
                      html += `<br/>Potentially newly suitable: <strong>${info.pct_potentially_newly_suitable}%</strong>`
                    }
                    html += `<br/>Uncertainty: ${info.uncertainty_score} (${info.uncertainty_level})`
                    html += `<br/>Elevation mean: ${info.mean_elevation_m} m`
                  }
                  html += '</div>'
                  layer.bindPopup(html)
                }}
              />
            )}
          </MapContainer>
        </div>

        {mapData?.terminology_note && (
          <div className="mt-2">
            <IntegrityBanner title="Suitability Interpretation" message={mapData.terminology_note} />
          </div>
        )}
      </div>
    </div>
  )
}
