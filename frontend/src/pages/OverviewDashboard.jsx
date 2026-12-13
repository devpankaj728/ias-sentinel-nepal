import { Link } from 'react-router-dom'
import {
  CheckCircle2,
  Database,
  FileWarning,
  Globe2,
  ShieldCheck,
  Sprout,
} from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import IntegrityBanner from '../components/IntegrityBanner'

export default function OverviewDashboard({
  overview,
  speciesData,
  dataSources,
  observationsData,
  loading,
  error,
}) {
  if (loading) {
    return (
      <div className="rounded-lg border border-[#24322a] bg-[#161e1a] p-6 text-sm text-[#9da89f]">
        Loading platform telemetry from FastAPI &amp; SQLite...
      </div>
    )
  }

  if (error) {
    return (
      <IntegrityBanner
        title="Backend connection unavailable"
        message={`Unable to load /api/overview (${error}). Start the FastAPI server on port 8000 and refresh.`}
      />
    )
  }

  const modules = overview?.modules || []
  const activeCount = modules.filter((m) => m.status === 'active').length

  // Build factual Recharts dataset strictly from live SQLite records (no synthetic values)
  const categoryMap = {}
  for (const src of dataSources?.items || []) {
    categoryMap[src.category] = (categoryMap[src.category] || 0) + 1
  }
  const sourceChartData = Object.entries(categoryMap).map(([category, count]) => ({
    category,
    count,
  }))

  const speciesChartData = (speciesData?.items || []).map((sp) => ({
    name: sp.scientific_name.split(' ').slice(0, 2).join(' '),
    observations: sp.observation_count || 0,
  }))

  const totalObservations = observationsData?.total ?? 0

  return (
    <div className="space-y-6">
      {/* Research Question Hero */}
      <section className="rounded-xl border border-[#2c4536] bg-gradient-to-br from-[#14281f] via-[#15201b] to-[#121614] p-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <span className="inline-flex items-center gap-2 rounded-full border border-[#36644a] bg-[#1a3829] px-3 py-1 text-xs font-medium text-[#9ae5b8]">
            <Globe2 className="h-3.5 w-3.5" />
            {overview?.phase_label}
          </span>
          <span className="text-xs text-[#9da89f]">
            Active Modules: <strong className="text-[#ece9e1]">{activeCount}</strong> / {modules.length}
          </span>
        </div>
        <h1 className="mt-4 text-2xl sm:text-3xl font-semibold tracking-tight text-[#f1efe9]">
          {overview?.project_name}
        </h1>
        <p className="mt-2 text-xs uppercase tracking-wider text-[#b8a88a] font-semibold">
          Core Research Question
        </p>
        <blockquote className="mt-1.5 text-base sm:text-lg text-[#d7dfd9] border-l-2 border-[#4c9a68] pl-4">
          “{overview?.research_question}”
        </blockquote>
      </section>

      {/* Honest Telemetry KPIs */}
      <section className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <div className="rounded-lg border border-[#26332c] bg-[#171f1b] p-4">
          <div className="flex items-center justify-between text-xs text-[#9da89f]">
            <span>Target Invasive Flora</span>
            <Sprout className="h-4 w-4 text-[#62b580]" />
          </div>
          <p className="mt-2 text-2xl font-semibold text-[#ece9e1]">
            {overview?.target_species_count ?? 0}
          </p>
          <p className="mt-1 text-xs text-[#89968c]">
            {overview?.total_species_count ?? 0} total registered in extensible SQLite schema
          </p>
        </div>

        <div className="rounded-lg border border-[#26332c] bg-[#171f1b] p-4">
          <div className="flex items-center justify-between text-xs text-[#9da89f]">
            <span>Georeferenced Observations</span>
            <FileWarning className="h-4 w-4 text-[#d98a2b]" />
          </div>
          <p className="mt-2 text-lg font-semibold text-[#e6c38d]">
            {totalObservations > 0 ? totalObservations : 'Data unavailable'}
          </p>
          <p className="mt-1 text-xs text-[#89968c]">
            {overview?.observation_status_label}
          </p>
        </div>

        <div className="rounded-lg border border-[#26332c] bg-[#171f1b] p-4">
          <div className="flex items-center justify-between text-xs text-[#9da89f]">
            <span>Climate &amp; Suitability Layers</span>
            <Database className="h-4 w-4 text-[#b8a88a]" />
          </div>
          <p className="mt-2 text-lg font-semibold text-[#e6c38d]">
            {overview?.climate_baseline_status?.includes('Data unavailable')
              ? 'Data unavailable'
              : overview?.current_phase >= 5
              ? 'CMIP6 & SDM Active'
              : 'Baseline Ready (Suitability Pending)'}
          </p>
          <p className="mt-1 text-xs text-[#89968c]">
            {overview?.climate_baseline_status}
          </p>
        </div>

        <div className="rounded-lg border border-[#26332c] bg-[#171f1b] p-4">
          <div className="flex items-center justify-between text-xs text-[#9da89f]">
            <span>Catalogued Data Sources</span>
            <ShieldCheck className="h-4 w-4 text-[#62b580]" />
          </div>
          <p className="mt-2 text-2xl font-semibold text-[#ece9e1]">
            {overview?.data_sources_catalogued ?? 0}
          </p>
          <p className="mt-1 text-xs text-[#89968c]">
            AI Model: {overview?.ai_model_accuracy_label}
          </p>
        </div>
      </section>

      <IntegrityBanner
        title="Scientific Integrity & Active System Scope"
        message={
          overview?.current_phase >= 5
            ? 'All observation counts, NASA POWER historical trends, Sentinel-2 NDVI ROIs, CMIP6 climate projections, and spatial-CV habitat suitability surfaces come directly from verified public datasets and reproducible models. Suitability never implies confirmed species presence or validated invasion probability.'
            : "All displayed observation counts, environmental transect stations, and AI plant identification test metrics come directly from live SQLite records and held-out evaluations. Climate suitability projections remain 'Data unavailable' until spatial modeling phases are approved."
        }
      />

      {/* Factual Recharts Telemetry */}
      <section className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="rounded-lg border border-[#26332c] bg-[#161e1a] p-5">
          <h2 className="text-sm font-semibold text-[#ece9e1]">
            Catalogued External Data Sources by Domain
          </h2>
          <p className="text-xs text-[#8fa195] mt-0.5 mb-4">
            Counts reflect verified entries in the SQLite <code className="text-[#9be7b9]">data_sources</code> table.
          </p>
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={sourceChartData} margin={{ top: 8, right: 12, left: -16, bottom: 8 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#243029" />
                <XAxis dataKey="category" tick={{ fill: '#9da89f', fontSize: 11 }} />
                <YAxis allowDecimals={false} tick={{ fill: '#9da89f', fontSize: 11 }} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#111614',
                    borderColor: '#2c3831',
                    color: '#ece9e1',
                    fontSize: '12px',
                  }}
                />
                <Bar dataKey="count" name="Datasets" fill="#4c9a68" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-lg border border-[#26332c] bg-[#161e1a] p-5">
          <h2 className="text-sm font-semibold text-[#ece9e1]">
            Stored Observation Records per Registered Species
          </h2>
          <p className="text-xs text-[#8fa195] mt-0.5 mb-4">
            Live SQLite record counts (0 indicates no records ingested/submitted yet — never padded).
          </p>
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={speciesChartData} margin={{ top: 8, right: 12, left: -16, bottom: 8 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#243029" />
                <XAxis dataKey="name" tick={{ fill: '#9da89f', fontSize: 11 }} />
                <YAxis allowDecimals={false} tick={{ fill: '#9da89f', fontSize: 11 }} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#111614',
                    borderColor: '#2c3831',
                    color: '#ece9e1',
                    fontSize: '12px',
                  }}
                />
                <Bar
                  dataKey="observations"
                  name="Observations"
                  fill="#b8a88a"
                  radius={[4, 4, 0, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </section>

      {/* Initial Target Species Preview */}
      <section className="rounded-lg border border-[#26332c] bg-[#161e1a] p-5">
        <div className="flex items-center justify-between gap-4 mb-4">
          <div>
            <h2 className="text-base font-semibold text-[#ece9e1]">
              Initial Target Invasive Alien Plant Species
            </h2>
            <p className="text-xs text-[#9da89f]">
              Seeded with GBIF Backbone &amp; iNaturalist identifiers; additional species can be added dynamically.
            </p>
          </div>
          <Link
            to="/species-explorer"
            className="rounded-md border border-[#34694d] bg-[#1a3829] px-3 py-1.5 text-xs font-medium text-[#a3e8bf] hover:bg-[#214734]"
          >
            Open Species Explorer
          </Link>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {(speciesData?.items || []).slice(0, 6).map((sp) => (
            <div
              key={sp.id}
              className="rounded-lg border border-[#28352e] bg-[#121815] p-4 flex flex-col justify-between"
            >
              <div>
                <div className="flex items-start justify-between gap-2">
                  <h3 className="text-sm font-semibold text-[#ece9e1]">{sp.common_name}</h3>
                  <span className="rounded bg-[#1e3528] px-2 py-0.5 text-[10px] font-medium text-[#92ddb1]">
                    {sp.family}
                  </span>
                </div>
                <p className="text-xs italic text-[#b8a88a] mt-0.5">{sp.scientific_name}</p>
                {sp.nepali_name && (
                  <p className="text-xs text-[#8fa195] mt-1">Nepali: {sp.nepali_name}</p>
                )}
                <p className="text-xs text-[#a5b0a8] mt-2 leading-relaxed">
                  {sp.ecology_summary}
                </p>
              </div>
              <div className="mt-3 pt-3 border-t border-[#212b25] text-[11px] text-[#89968c] space-y-1">
                <div>GBIF TaxonKey: {sp.gbif_taxon_key ?? 'N/A'} &middot; iNat ID: {sp.inat_taxon_id ?? 'N/A'}</div>
                <div className="text-[#d9b27a]">Observations: {sp.observation_data_status}</div>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* 19 Modules Status Matrix */}
      <section className="rounded-lg border border-[#26332c] bg-[#161e1a] p-5">
        <h2 className="text-base font-semibold text-[#ece9e1]">
          Platform Module Architecture (19 Modules)
        </h2>
        <p className="text-xs text-[#9da89f] mt-1 mb-4">
          Every module in the master architecture is registered and routable, displaying live functionality as phases progress.
        </p>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
          {modules.map((mod) => {
            const isActive = mod.status === 'active'
            return (
              <div
                key={mod.id}
                className="rounded-md border border-[#25312a] bg-[#121815] p-3 text-xs"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-[#e6e4dc]">
                    {mod.id}. {mod.name}
                  </span>
                  <span
                    className={`rounded px-1.5 py-0.5 text-[10px] font-medium ${
                      isActive
                        ? 'bg-[#1f4d36] text-[#9be7b9]'
                        : 'bg-[#1c231f] text-[#8e9a91]'
                    }`}
                  >
                    {isActive ? 'Active' : mod.phase_target}
                  </span>
                </div>
                <p className="mt-1.5 text-[#94a097] leading-relaxed">{mod.summary}</p>
              </div>
            )
          })}
        </div>
      </section>

      {/* Scientific Integrity Charter */}
      <section className="rounded-lg border border-[#26332c] bg-[#161e1a] p-5">
        <div className="flex items-center gap-2 mb-3">
          <CheckCircle2 className="h-4 w-4 text-[#62b580]" />
          <h2 className="text-base font-semibold text-[#ece9e1]">
            Mandatory Scientific Integrity Rules
          </h2>
        </div>
        <ul className="grid grid-cols-1 md:grid-cols-2 gap-2.5 text-xs text-[#bcc5be]">
          {(overview?.integrity_principles || []).map((rule) => (
            <li
              key={rule.code}
              className="rounded border border-[#243029] bg-[#121815] px-3 py-2"
            >
              <span className="font-mono text-[10px] text-[#77b68d] block mb-0.5">
                {rule.code}
              </span>
              {rule.statement}
            </li>
          ))}
        </ul>
      </section>
    </div>
  )
}
