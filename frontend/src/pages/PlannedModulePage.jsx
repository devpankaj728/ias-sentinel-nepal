import { Clock, Database } from 'lucide-react'
import IntegrityBanner from '../components/IntegrityBanner'

const MODULE_SCIENTIFIC_NOTES = {
  'plant-identification': {
    caveat:
      'Unknown or unsupported outputs will never be treated as proof that a specimen is non-invasive, and the system will never claim universal plant coverage.',
    inputs: ['Pl@ntNet-300K (Zenodo 10419064)', 'Selected pretrained botanical classifier'],
  },
  'climate-analysis': {
    caveat:
      'Coarse climate grids in steep Himalayan topography require elevation-aware downscaling and explicit uncertainty bounds.',
    inputs: ['NASA POWER', 'WorldClim v2.1', 'CHELSA Climate', 'USGS SRTM Elevation'],
  },
  'current-suitability': {
    caveat:
      'Habitat suitability represents modeled environmental compatibility only—not confirmed occurrence or invasion probability.',
    inputs: ['GBIF & iNaturalist verified Nepal records', 'Baseline bioclimatic layers'],
  },
  'future-scenarios': {
    caveat:
      'CMIP6 & SSP scenarios are exploratory climate projections, not guaranteed predictions.',
    inputs: ['CMIP6 downscaled SSP layers (WorldClim / CHELSA)', 'Baseline suitability model'],
  },
  'newly-suitable-areas': {
    caveat:
      'Projected suitability expansion highlights priority monitoring zones rather than confirmed future invasion.',
    inputs: ['Baseline vs. CMIP6 SSP suitability rasters', 'Nepal elevation & land-cover masks'],
  },
  'distribution-map': {
    caveat:
      'Observation density reflects reporting effort as well as ecological presence; unverified citizen submissions are styled distinctly.',
    inputs: ['GBIF OpenAPI', 'iNaturalist API', 'OpenStreetMap Nepal boundaries'],
  },
  'protected-areas': {
    caveat:
      'Suitability inside a protected area boundary indicates environmental exposure requiring field verification, not confirmed establishment.',
    inputs: ['Protected-area boundary polygons', 'Suitability & verified occurrence layers'],
  },
  'citizen-reporting': {
    caveat:
      'All citizen science submissions are explicitly labeled as unverified until reviewed; expert verification is never fabricated.',
    inputs: ['Field coordinates', 'Specimen photograph', 'Reviewer verification workflow'],
  },
  'early-warning': {
    caveat:
      'Early-warning alerts prioritize field investigation and never claim confirmed biological invasion without verification.',
    inputs: ['Newly suitable zones', 'Protected area proximity', 'Unverified & verified reports'],
  },
  'priority-ranking': {
    caveat:
      'Rankings reflect transparent multi-criteria scoring with explicit data-gap penalties where evidence is insufficient.',
    inputs: ['Suitability shifts', 'Sampling gap analysis', 'Dispersal corridor proximity'],
  },
  'historical-trends': {
    caveat:
      'Historical observation counts are normalized or contextualized by reporting effort so sampling growth is not misread as biological spread.',
    inputs: ['NASA POWER time series', 'GBIF / iNaturalist observation timestamps'],
  },
  'satellite-monitoring': {
    caveat:
      'Satellite vegetation indices (NDVI/EVI) detect canopy/phenology change and do NOT prove invasive plant species presence.',
    inputs: ['USGS EarthExplorer / Sentinel-2 / Landsat multispectral products'],
  },
  'spread-pathways': {
    caveat:
      'Corridor overlays show potential anthropogenic/hydrological dispersal pathways requiring ground validation.',
    inputs: ['OpenStreetMap road & river networks', 'DEM elevation corridors'],
  },
  'knowledge-centre': {
    caveat:
      'Research summaries cite verified literature, dataset licenses, and ecological references only.',
    inputs: ['Peer-reviewed Nepal IAS literature', 'GBIF/CHELSA/WorldClim documentation'],
  },
  'reports-downloads': {
    caveat:
      'Exports include provenance metadata, dataset attribution, uncertainty flags, and verification status.',
    inputs: ['SQLite observations', 'Suitability outputs', 'Data source citations'],
  },
}

export default function PlannedModulePage({ slug, title, overview }) {
  const mod = (overview?.modules || []).find((m) => m.slug === slug)
  const details = MODULE_SCIENTIFIC_NOTES[slug] || {
    caveat: 'No synthetic or placeholder scientific values are displayed prior to verified data ingestion.',
    inputs: ['Pending upstream dataset ingestion'],
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <span className="text-xs uppercase tracking-wider text-[#b8a88a] font-semibold">
            {mod?.category || 'Platform Module'} &middot; {mod?.phase_target || 'Upcoming Phase'}
          </span>
          <h1 className="text-2xl font-semibold text-[#ece9e1] mt-1">
            {mod?.name || title}
          </h1>
        </div>
        <span className="inline-flex items-center gap-1.5 rounded-full border border-[#5b4827] bg-[#211b11] px-3 py-1 text-xs font-medium text-[#e6c38d]">
          <Clock className="h-3.5 w-3.5" />
          Scheduled: {mod?.phase_target || 'Upcoming Phase'}
        </span>
      </div>

      <IntegrityBanner
        title="Data unavailable / Insufficient data (Phase 1)"
        message="Consistent with mandatory scientific integrity rules, this module displays no fabricated numbers, mock charts, or synthetic predictions before its real data and modeling pipeline is implemented."
      />

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
        <div className="rounded-lg border border-[#26332c] bg-[#161e1a] p-5 space-y-2">
          <h2 className="text-sm font-semibold text-[#ece9e1]">Module Scope</h2>
          <p className="text-[#bcc5be] leading-relaxed">
            {mod?.summary || 'Module registered in the master IAS Sentinel Nepal architecture.'}
          </p>
          <p className="pt-2 text-[#d9b27a] leading-relaxed">
            <strong>Scientific Guardrail:</strong> {details.caveat}
          </p>
        </div>

        <div className="rounded-lg border border-[#26332c] bg-[#161e1a] p-5 space-y-2">
          <h2 className="text-sm font-semibold text-[#ece9e1] flex items-center gap-2">
            <Database className="h-4 w-4 text-[#62b580]" />
            Required Upstream Inputs
          </h2>
          <ul className="list-disc list-inside space-y-1 text-[#bcc5be]">
            {details.inputs.map((inp) => (
              <li key={inp}>{inp}</li>
            ))}
          </ul>
          <p className="pt-2 text-[#89968c]">
            Current telemetry status: <strong>Data unavailable</strong>
          </p>
        </div>
      </div>
    </div>
  )
}
