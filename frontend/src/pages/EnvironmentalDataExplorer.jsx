import { useCallback, useEffect, useState } from 'react'
import {
  AlertTriangle,
  CheckCircle2,
  Database,
  Download,
  ExternalLink,
  FileSpreadsheet,
  HardDrive,
  Microscope,
  RefreshCw,
  ShieldCheck,
  Upload,
} from 'lucide-react'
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
import IntegrityBanner from '../components/IntegrityBanner'
import {
  fetchDataQuality,
  fetchDatasetsInventory,
  fetchDataStatistics,
  getExportUrl,
  triggerEnvironmentalImport,
  triggerGbifImport,
  triggerInatImport,
  triggerPlantnetAudit,
  uploadTabularFile,
} from '../services/api'

export default function EnvironmentalDataExplorer({ dataSources, onDataMutated }) {
  const [activeTab, setActiveTab] = useState('inventory')
  const [categoryFilter, setCategoryFilter] = useState('All')

  const [stats, setStats] = useState(null)
  const [datasetsData, setDatasetsData] = useState(null)
  const [qualityData, setQualityData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [actionBusy, setActionBusy] = useState(null)
  const [actionBanner, setActionBanner] = useState(null)
  const [actionError, setActionError] = useState(null)

  const [uploadFile, setUploadFile] = useState(null)
  const [uploadSourceLabel, setUploadSourceLabel] = useState('field_survey_upload')
  const [uploadLicense, setUploadLicense] = useState('CC-BY-4.0 (Uploader attribution)')

  const refreshExplorer = useCallback(async () => {
    setLoading(true)
    try {
      const [st, ds, ql] = await Promise.all([
        fetchDataStatistics(),
        fetchDatasetsInventory(),
        fetchDataQuality(),
      ])
      setStats(st)
      setDatasetsData(ds)
      setQualityData(ql)
    } catch (err) {
      setActionError(err?.message || 'Failed to load data statistics & inventory.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    refreshExplorer()
  }, [refreshExplorer])

  async function runAction(label, fn) {
    setActionBusy(label)
    setActionError(null)
    setActionBanner(null)
    try {
      const res = await fn()
      setActionBanner(
        res?.quality_report?.cleaning_summary ||
          `${label} completed successfully.`
      )
      await refreshExplorer()
      if (onDataMutated) {
        await onDataMutated()
      }
    } catch (err) {
      setActionError(err?.response?.data?.detail || err?.message || `${label} failed.`)
    } finally {
      setActionBusy(null)
    }
  }

  async function handleUploadSubmit(e) {
    e.preventDefault()
    if (!uploadFile) {
      setActionError('Please select a .csv or .xlsx file first.')
      return
    }
    await runAction('Upload CSV/XLSX', () =>
      uploadTabularFile(uploadFile, uploadSourceLabel, uploadLicense)
    )
    setUploadFile(null)
  }

  const items = dataSources?.items || []
  const categories = ['All', ...new Set(items.map((item) => item.category))]
  const filteredSources =
    categoryFilter === 'All'
      ? items
      : items.filter((item) => item.category === categoryFilter)

  const inventoryItems = datasetsData?.items || []
  const qualityItems = qualityData?.items || []
  const plantnetAudit = datasetsData?.plantnet_audit
  const inventoryReport = datasetsData?.inventory_report

  const speciesChartData = (stats?.species_breakdown || []).map((s) => ({
    name: s.scientific_name,
    Nepal: s.nepal_observations,
    Broader: s.broader_observations,
  }))

  return (
    <div className="space-y-6">
      {/* Header & Export Options */}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-[#ece9e1] flex items-center gap-2">
            <Database className="h-6 w-6 text-[#62b580]" />
            Environmental &amp; Occurrence Data Explorer
          </h1>
          <p className="text-sm text-[#9da89f] mt-1">
            Real dataset ingestion, cleaning &amp; quality validation, Pl@ntNet-300K coverage audit, CSV/XLSX upload, and multi-format export.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <a
            href={getExportUrl('csv')}
            className="inline-flex items-center gap-1.5 rounded-md border border-[#34694d] bg-[#1a3829] px-3 py-1.5 text-xs font-medium text-[#a3e8bf] hover:bg-[#234a37]"
          >
            <Download className="h-3.5 w-3.5" /> Export CSV
          </a>
          <a
            href={getExportUrl('json')}
            className="inline-flex items-center gap-1.5 rounded-md border border-[#2c3831] bg-[#161e1a] px-3 py-1.5 text-xs font-medium text-[#d7dfd9] hover:border-[#4c9a68]"
          >
            <Download className="h-3.5 w-3.5" /> Export JSON
          </a>
          <a
            href={getExportUrl('geojson')}
            className="inline-flex items-center gap-1.5 rounded-md border border-[#2c3831] bg-[#161e1a] px-3 py-1.5 text-xs font-medium text-[#d7dfd9] hover:border-[#4c9a68]"
          >
            <Download className="h-3.5 w-3.5" /> Export GeoJSON
          </a>
        </div>
      </div>

      {/* Live Storage & Record Statistics */}
      <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
        <div className="rounded-lg border border-[#26332c] bg-[#171f1b] p-4">
          <p className="text-[11px] text-[#9da89f]">Total Stored Occurrences</p>
          <p className="mt-1.5 text-2xl font-semibold text-[#ece9e1]">
            {stats?.observations?.total ?? 0}
          </p>
          <p className="mt-1 text-[11px] text-[#89968c]">
            {stats?.observations?.nepal ?? 0} Nepal &middot; {stats?.observations?.broader ?? 0} Broader
          </p>
        </div>

        <div className="rounded-lg border border-[#26332c] bg-[#171f1b] p-4">
          <p className="text-[11px] text-[#9da89f]">Verification Separation</p>
          <p className="mt-1.5 text-lg font-semibold text-[#9be7b9]">
            {stats?.observations?.verified ?? 0} Verified
          </p>
          <p className="mt-1 text-[11px] text-[#e6c38d]">
            {stats?.observations?.unverified_citizen ?? 0} Unverified Citizen / Uploaded
          </p>
        </div>

        <div className="rounded-lg border border-[#26332c] bg-[#171f1b] p-4">
          <p className="text-[11px] text-[#9da89f]">Environmental Records</p>
          <p className="mt-1.5 text-2xl font-semibold text-[#ece9e1]">
            {stats?.environmental?.environmental_records ?? 0}
          </p>
          <p className="mt-1 text-[11px] text-[#89968c]">
            {stats?.environmental?.climate_datasets ?? 0} datasets &middot; {stats?.environmental?.climate_scenarios ?? 0} scenarios
          </p>
        </div>

        <div className="rounded-lg border border-[#26332c] bg-[#171f1b] p-4">
          <p className="text-[11px] text-[#9da89f]">Dataset Inventory</p>
          <p className="mt-1.5 text-2xl font-semibold text-[#ece9e1]">
            {stats?.datasets_in_inventory ?? 0}
          </p>
          <p className="mt-1 text-[11px] text-[#89968c]">
            {stats?.quality_reports_count ?? 0} cleaning quality reports
          </p>
        </div>

        <div className="rounded-lg border border-[#26332c] bg-[#171f1b] p-4">
          <div className="flex items-center justify-between text-[11px] text-[#9da89f]">
            <span>Available Disk Storage</span>
            <HardDrive className="h-3.5 w-3.5 text-[#62b580]" />
          </div>
          <p className="mt-1.5 text-2xl font-semibold text-[#ece9e1]">
            {stats?.storage?.free_gb ?? '—'} GB
          </p>
          <p className="mt-1 text-[11px] text-[#89968c]">
            of {stats?.storage?.total_gb ?? '—'} GB total
          </p>
        </div>
      </section>

      {/* Import & Inspection Controls */}
      <section className="rounded-lg border border-[#2c4536] bg-[#14201a] p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-sm font-semibold text-[#ece9e1]">
              Live Public API Import &amp; Audit Controls
            </h2>
            <p className="text-xs text-[#9da89f]">
              Raw responses are preserved under <code className="text-[#9be7b9]">data/raw/</code> and cleaned separately into <code className="text-[#9be7b9]">data/processed/</code>.
            </p>
          </div>
          <button
            type="button"
            onClick={refreshExplorer}
            disabled={loading || !!actionBusy}
            className="inline-flex items-center gap-1.5 rounded border border-[#2c3831] bg-[#161e1a] px-2.5 py-1.5 text-xs text-[#bcc5be] hover:border-[#4c9a68]"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
          <button
            type="button"
            disabled={!!actionBusy}
            onClick={() => runAction('GBIF Import', triggerGbifImport)}
            className="rounded-md border border-[#34694d] bg-[#1a3829] px-3 py-2 text-left text-xs hover:bg-[#224936] disabled:opacity-50"
          >
            <span className="font-semibold text-[#a5e6be] block">
              {actionBusy === 'GBIF Import' ? 'Importing GBIF...' : 'Import GBIF Occurrences'}
            </span>
            <span className="text-[11px] text-[#9ebaa8]">
              Target IAS (Nepal + broader sample)
            </span>
          </button>

          <button
            type="button"
            disabled={!!actionBusy}
            onClick={() => runAction('iNaturalist Import', triggerInatImport)}
            className="rounded-md border border-[#34694d] bg-[#1a3829] px-3 py-2 text-left text-xs hover:bg-[#224936] disabled:opacity-50"
          >
            <span className="font-semibold text-[#a5e6be] block">
              {actionBusy === 'iNaturalist Import'
                ? 'Importing iNaturalist...'
                : 'Import iNaturalist Records'}
            </span>
            <span className="text-[11px] text-[#9ebaa8]">
              Preserves Research-Grade vs Needs-ID
            </span>
          </button>

          <button
            type="button"
            disabled={!!actionBusy}
            onClick={() => runAction('Environmental Import', triggerEnvironmentalImport)}
            className="rounded-md border border-[#4f5d42] bg-[#1e271a] px-3 py-2 text-left text-xs hover:bg-[#273322] disabled:opacity-50"
          >
            <span className="font-semibold text-[#cfe6b5] block">
              {actionBusy === 'Environmental Import'
                ? 'Collecting Climate & GIS...'
                : 'Collect Climate & GIS'}
            </span>
            <span className="text-[11px] text-[#a7b59c]">
              NASA POWER, DEM, OSM Protected Areas &amp; Raster Probes
            </span>
          </button>

          <button
            type="button"
            disabled={!!actionBusy}
            onClick={() => runAction('Pl@ntNet-300K Audit', triggerPlantnetAudit)}
            className="rounded-md border border-[#5b4827] bg-[#241e13] px-3 py-2 text-left text-xs hover:bg-[#302819] disabled:opacity-50"
          >
            <span className="font-semibold text-[#e6c38d] block">
              {actionBusy === 'Pl@ntNet-300K Audit'
                ? 'Auditing Pl@ntNet-300K...'
                : 'Audit Pl@ntNet-300K'}
            </span>
            <span className="text-[11px] text-[#cbb896]">
              Inspect taxa coverage, license &amp; size
            </span>
          </button>
        </div>

        {actionBanner && (
          <div className="rounded border border-[#34694d] bg-[#13291d] px-3 py-2 text-xs text-[#a5e6be] flex items-center gap-2">
            <CheckCircle2 className="h-4 w-4 shrink-0" />
            <span>{actionBanner}</span>
          </div>
        )}
        {actionError && (
          <div className="rounded border border-[#7c3535] bg-[#2a1515] px-3 py-2 text-xs text-[#f2b5b5] flex items-center gap-2">
            <AlertTriangle className="h-4 w-4 shrink-0" />
            <span>{actionError}</span>
          </div>
        )}
      </section>

      {/* Tabs */}
      <div className="flex flex-wrap gap-2 border-b border-[#24322a] pb-2 text-xs">
        {[
          { id: 'inventory', label: `Dataset Inventory (${inventoryItems.length})` },
          { id: 'quality', label: `Data Quality Reports (${qualityItems.length})` },
          { id: 'plantnet', label: 'Pl@ntNet-300K Coverage Audit' },
          { id: 'upload', label: 'Upload CSV / XLSX' },
          { id: 'sources', label: `External Sources & Licenses (${items.length})` },
        ].map((tab) => (
          <button
            key={tab.id}
            type="button"
            onClick={() => setActiveTab(tab.id)}
            className={`rounded-md px-3 py-1.5 font-medium transition-colors ${
              activeTab === tab.id
                ? 'bg-[#1b3a2b] text-[#a5e6be] border border-[#34694d]'
                : 'bg-[#151c18] text-[#9da89f] border border-[#24322a] hover:text-[#ece9e1]'
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* Tab 1: Dataset Inventory & Species Chart */}
      {activeTab === 'inventory' && (
        <div className="space-y-6">
          <div className="rounded-lg border border-[#26332c] bg-[#161e1a] p-5">
            <h2 className="text-sm font-semibold text-[#ece9e1]">
              Cleaned Observations by Target Species (Nepal vs. Broader Reference)
            </h2>
            <p className="text-xs text-[#8fa195] mt-0.5 mb-4">
              Counts reflect actual cleaned records stored in SQLite; zero fabricated observations.
            </p>
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={speciesChartData} margin={{ top: 8, right: 16, left: -12, bottom: 8 }}>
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
                  <Legend wrapperStyle={{ fontSize: '12px' }} />
                  <Bar dataKey="Nepal" stackId="a" fill="#4c9a68" />
                  <Bar dataKey="Broader" stackId="a" fill="#b8a88a" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="rounded-lg border border-[#26332c] bg-[#161e1a] overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-[#24322a] bg-[#121815] text-[#9da89f] uppercase text-[10px]">
                <tr>
                  <th className="px-4 py-3">Dataset</th>
                  <th className="px-4 py-3">Domain / Layer</th>
                  <th className="px-4 py-3">Records</th>
                  <th className="px-4 py-3">License &amp; Attribution</th>
                  <th className="px-4 py-3">Status &amp; Path</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#202a24]">
                {inventoryItems.length === 0 && (
                  <tr>
                    <td colSpan={5} className="px-4 py-6 text-center text-[#9da89f]">
                      No datasets ingested yet. Use the import controls above to collect real public data.
                    </td>
                  </tr>
                )}
                {inventoryItems.map((ds) => (
                  <tr key={ds.id} className="hover:bg-[#1a241f]">
                    <td className="px-4 py-3 align-top">
                      <p className="font-semibold text-[#ece9e1]">{ds.name}</p>
                      <p className="font-mono text-[10px] text-[#77b68d]">{ds.code}</p>
                      {ds.notes && <p className="text-[11px] text-[#8fa195] mt-1">{ds.notes}</p>}
                    </td>
                    <td className="px-4 py-3 align-top text-[#bcc5be]">
                      <div>{ds.domain}</div>
                      <span className="inline-block mt-1 rounded bg-[#1d2621] px-1.5 py-0.5 text-[10px] text-[#b8a88a]">
                        {ds.layer_type} &middot; {ds.file_format || 'N/A'}
                      </span>
                    </td>
                    <td className="px-4 py-3 align-top text-[#ece9e1]">
                      <div className="font-semibold">{ds.record_count}</div>
                      <div className="text-[11px] text-[#8fa195]">
                        NP: {ds.nepal_record_count} / Broader: {ds.broader_record_count}
                      </div>
                    </td>
                    <td className="px-4 py-3 align-top text-[#bcc5be] max-w-xs">
                      <div>{ds.license_summary}</div>
                      {ds.attribution && (
                        <div className="text-[11px] text-[#89968c] mt-0.5">{ds.attribution}</div>
                      )}
                    </td>
                    <td className="px-4 py-3 align-top">
                      <span className="inline-block rounded bg-[#1b3a2b] px-2 py-0.5 text-[10px] font-medium text-[#9be7b9]">
                        {ds.status}
                      </span>
                      {ds.file_path && (
                        <div className="font-mono text-[10px] text-[#8fa195] mt-1 break-all">
                          {ds.file_path}
                        </div>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {inventoryReport && (
            <div className="rounded-lg border border-[#26332c] bg-[#161e1a] p-5 space-y-3 text-xs">
              <h3 className="text-sm font-semibold text-[#ece9e1]">
                Missing Data Gaps &amp; Manual Tasks (Inventory Report)
              </h3>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div>
                  <p className="font-semibold text-[#e6c38d] mb-1.5">Missing Data &amp; Scope Limits</p>
                  <ul className="list-disc list-inside space-y-1 text-[#bcc5be]">
                    {(inventoryReport.missing_data_gaps || []).map((gap, i) => (
                      <li key={i}>{gap}</li>
                    ))}
                  </ul>
                </div>
                <div>
                  <p className="font-semibold text-[#9be7b9] mb-1.5">Recommended Manual Tasks</p>
                  <ul className="list-disc list-inside space-y-1 text-[#bcc5be]">
                    {(inventoryReport.manual_tasks || []).map((t, i) => (
                      <li key={i}>{t}</li>
                    ))}
                  </ul>
                </div>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Tab 2: Data Quality Reports */}
      {activeTab === 'quality' && (
        <div className="space-y-4">
          {qualityItems.length === 0 ? (
            <IntegrityBanner
              title="No data-quality reports generated yet"
              message="Run a GBIF/iNaturalist import or upload a CSV/XLSX table to generate real cleaning and validation metrics."
            />
          ) : (
            qualityItems.map((qr) => (
              <div
                key={qr.id}
                className="rounded-lg border border-[#26332c] bg-[#161e1a] p-5 space-y-3 text-xs"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h3 className="text-sm font-semibold text-[#ece9e1]">{qr.dataset_name}</h3>
                    <p className="text-[#8fa195] mt-0.5">{qr.cleaning_summary}</p>
                  </div>
                  <span className="font-mono text-[10px] rounded bg-[#121815] px-2 py-1 text-[#9be7b9]">
                    {qr.dataset_code}
                  </span>
                </div>

                <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-2">
                  {[
                    ['Raw Rows', qr.total_raw_records],
                    ['Cleaned Valid', qr.valid_cleaned_records],
                    ['Duplicates Removed', qr.duplicates_removed],
                    ['Invalid Coords', qr.invalid_coordinates_removed],
                    ['Taxon Mismatches', qr.taxonomic_mismatches],
                    ['Missing Dates', qr.missing_date_count],
                    ['Nepal / Broader', `${qr.nepal_records} / ${qr.broader_records}`],
                  ].map(([lbl, val]) => (
                    <div
                      key={lbl}
                      className="rounded border border-[#233029] bg-[#121815] px-2.5 py-2"
                    >
                      <div className="text-[10px] text-[#8fa195]">{lbl}</div>
                      <div className="text-sm font-semibold text-[#ece9e1] mt-0.5">{val}</div>
                    </div>
                  ))}
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pt-1">
                  <div className="rounded border border-[#233029] bg-[#121815] p-3">
                    <p className="font-semibold text-[#d7dfd9] mb-1">License Breakdown</p>
                    <pre className="text-[11px] text-[#9da89f] overflow-x-auto">
                      {JSON.stringify(qr.license_breakdown, null, 2)}
                    </pre>
                  </div>
                  <div className="rounded border border-[#233029] bg-[#121815] p-3">
                    <p className="font-semibold text-[#d7dfd9] mb-1">
                      Geographic Coverage &amp; Missing Values
                    </p>
                    <pre className="text-[11px] text-[#9da89f] overflow-x-auto">
                      {JSON.stringify(
                        {
                          geographic_coverage: qr.geographic_coverage,
                          missing_values: qr.missing_values,
                        },
                        null,
                        2
                      )}
                    </pre>
                  </div>
                </div>
              </div>
            ))
          )}
        </div>
      )}

      {/* Tab 3: Pl@ntNet-300K Coverage Audit */}
      {activeTab === 'plantnet' && (
        <div className="space-y-4">
          {!plantnetAudit ? (
            <IntegrityBanner
              title="Pl@ntNet-300K audit not yet run"
              message="Click 'Audit Pl@ntNet-300K' above to inspect Zenodo 10419064 metadata, licensing, storage requirements, and actual species coverage for Nepal's target invasive plants."
            />
          ) : (
            <div className="rounded-lg border border-[#26332c] bg-[#161e1a] p-5 space-y-4 text-xs">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <h2 className="text-base font-semibold text-[#ece9e1] flex items-center gap-2">
                    <Microscope className="h-4 w-4 text-[#62b580]" />
                    Pl@ntNet-300K Species Coverage &amp; Suitability Audit
                  </h2>
                  <p className="text-[#9da89f] mt-1">{plantnetAudit.download_decision_reason}</p>
                </div>
                <span className="rounded bg-[#211b11] border border-[#5b4827] px-2.5 py-1 text-[#e6c38d]">
                  images.zip: {plantnetAudit.images_zip_size_gb ?? plantnetAudit.total_archive_size_gb} GB &middot; Free Disk:{' '}
                  {plantnetAudit.local_free_storage_gb} GB
                </span>
              </div>

              {plantnetAudit.class_balance_stats && (
                <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-6 gap-2">
                  {[
                    ['Total Images', plantnetAudit.class_balance_stats.total_images],
                    ['Min / Species', plantnetAudit.class_balance_stats.min_images_per_species],
                    ['Median / Species', plantnetAudit.class_balance_stats.median_images_per_species],
                    ['Max / Species', plantnetAudit.class_balance_stats.max_images_per_species],
                    ['Classes < 20 imgs', plantnetAudit.class_balance_stats.classes_with_under_20_images],
                    ['Classes > 1000 imgs', plantnetAudit.class_balance_stats.classes_with_over_1000_images],
                  ].map(([lbl, val]) => (
                    <div
                      key={lbl}
                      className="rounded border border-[#233029] bg-[#121815] px-2.5 py-2"
                    >
                      <div className="text-[10px] text-[#8fa195]">{lbl}</div>
                      <div className="text-sm font-semibold text-[#ece9e1] mt-0.5">{val}</div>
                    </div>
                  ))}
                </div>
              )}

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div className="rounded border border-[#233029] bg-[#121815] p-3 space-y-1.5">
                  <p className="font-semibold text-[#ece9e1]">License &amp; Attribution</p>
                  <p className="text-[#bcc5be]">{plantnetAudit.license_assessment}</p>
                </div>
                <div className="rounded border border-[#233029] bg-[#121815] p-3 space-y-1.5">
                  <p className="font-semibold text-[#ece9e1]">Class Balance &amp; Quality Notes</p>
                  <p className="text-[#bcc5be]">{plantnetAudit.class_balance_and_quality_notes}</p>
                </div>
              </div>

              <div>
                <h3 className="text-sm font-semibold text-[#ece9e1] mb-2">
                  Target Invasive Species Coverage Check ({plantnetAudit.target_species_covered_count} /{' '}
                  {plantnetAudit.target_species_total_checked} exact matches across{' '}
                  {plantnetAudit.total_species_in_dataset} Pl@ntNet-300K classes)
                </h3>
                <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                  {(plantnetAudit.target_invasive_species_coverage || []).map((cov) => (
                    <div
                      key={cov.scientific_name}
                      className="rounded border border-[#26332c] bg-[#121815] p-3 space-y-1.5"
                    >
                      <p className="font-semibold text-[#ece9e1] italic">{cov.scientific_name}</p>
                      <p className="text-[#8fa195]">{cov.common_name}</p>
                      <span
                        className={`inline-block rounded px-2 py-0.5 text-[10px] font-medium ${
                          cov.exact_match_in_plantnet300k
                            ? 'bg-[#1f4d36] text-[#9be7b9]'
                            : 'bg-[#331b1b] text-[#f2b5b5]'
                        }`}
                      >
                        {cov.exact_match_in_plantnet300k
                          ? `Present (ID: ${cov.matched_plantnet_id}, ${cov.image_count_in_dataset ?? '?'} imgs)`
                          : 'Absent from Pl@ntNet-300K'}
                      </span>
                      <p className="text-[11px] text-[#9da89f]">
                        Same-genus classes in dataset: {cov.same_genus_species_count}
                      </p>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Tab 4: Upload CSV / XLSX */}
      {activeTab === 'upload' && (
        <form
          onSubmit={handleUploadSubmit}
          className="rounded-lg border border-[#26332c] bg-[#161e1a] p-5 space-y-4 text-xs"
        >
          <div className="flex items-center gap-2">
            <FileSpreadsheet className="h-5 w-5 text-[#62b580]" />
            <div>
              <h2 className="text-sm font-semibold text-[#ece9e1]">
                Upload Occurrence Spreadsheet (CSV or XLSX)
              </h2>
              <p className="text-[#9da89f]">
                Recognizes columns such as <code>scientific_name</code>, <code>latitude</code>,{' '}
                <code>longitude</code>, <code>observed_at</code>, <code>elevation_m</code>,{' '}
                <code>province_or_district</code>, and <code>license</code>. All rows pass through coordinate, taxonomic, date, and duplicate cleaning.
              </p>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <label className="space-y-1">
              <span className="text-[#9da89f]">Select .csv or .xlsx File *</span>
              <input
                type="file"
                accept=".csv,.xlsx,.xls"
                onChange={(e) => setUploadFile(e.target.files?.[0] || null)}
                className="block w-full rounded border border-[#2c3831] bg-[#101512] px-2.5 py-1.5 text-[#ece9e1]"
              />
            </label>
            <label className="space-y-1">
              <span className="text-[#9da89f]">Source Tag</span>
              <input
                value={uploadSourceLabel}
                onChange={(e) => setUploadSourceLabel(e.target.value)}
                className="w-full rounded border border-[#2c3831] bg-[#101512] px-2.5 py-1.5 text-[#ece9e1]"
              />
            </label>
            <label className="space-y-1">
              <span className="text-[#9da89f]">Default License</span>
              <input
                value={uploadLicense}
                onChange={(e) => setUploadLicense(e.target.value)}
                className="w-full rounded border border-[#2c3831] bg-[#101512] px-2.5 py-1.5 text-[#ece9e1]"
              />
            </label>
          </div>

          <button
            type="submit"
            disabled={!!actionBusy}
            className="inline-flex items-center gap-1.5 rounded-md bg-[#2a6b49] px-4 py-2 text-xs font-medium text-white hover:bg-[#338058] disabled:opacity-50"
          >
            <Upload className="h-3.5 w-3.5" />
            {actionBusy === 'Upload CSV/XLSX' ? 'Cleaning & Persisting...' : 'Upload, Clean & Persist'}
          </button>
        </form>
      )}

      {/* Tab 5: External Sources & Licenses */}
      {activeTab === 'sources' && (
        <div className="space-y-4">
          <div className="flex flex-wrap gap-1.5">
            {categories.map((cat) => (
              <button
                key={cat}
                type="button"
                onClick={() => setCategoryFilter(cat)}
                className={`rounded-md border px-2.5 py-1 text-xs ${
                  categoryFilter === cat
                    ? 'border-[#4c9a68] bg-[#1b3b2a] text-[#a5e6be]'
                    : 'border-[#2c3831] bg-[#161e1a] text-[#bcc5be]'
                }`}
              >
                {cat}
              </button>
            ))}
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            {filteredSources.map((src) => (
              <div
                key={src.id}
                className="rounded-lg border border-[#26332c] bg-[#161e1a] p-5 flex flex-col justify-between space-y-3"
              >
                <div>
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <span className="text-[10px] uppercase tracking-wider text-[#b8a88a] font-semibold">
                        {src.category}
                      </span>
                      <h2 className="text-base font-semibold text-[#ece9e1] mt-0.5">
                        {src.name}
                      </h2>
                    </div>
                    <a
                      href={src.url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 rounded border border-[#2c3831] bg-[#121815] px-2 py-1 text-[11px] text-[#9ae5b8] hover:border-[#4c9a68]"
                    >
                      Portal <ExternalLink className="h-3 w-3" />
                    </a>
                  </div>

                  <div className="mt-3 space-y-2 text-xs text-[#bcc5be]">
                    <p>
                      <strong className="text-[#ece9e1]">License:</strong> {src.license_summary}
                    </p>
                    <p>
                      <strong className="text-[#ece9e1]">Coverage:</strong> {src.coverage_notes}
                    </p>
                    <p>
                      <strong className="text-[#ece9e1]">Access Method:</strong> {src.access_method}
                    </p>
                    <p className="text-[#a5b0a8]">
                      <strong className="text-[#ece9e1]">Suitability &amp; Caveats:</strong>{' '}
                      {src.suitability_notes}
                    </p>
                  </div>
                </div>

                <div className="pt-3 border-t border-[#222e27] flex items-center justify-between text-[11px]">
                  <span className="text-[#849087]">Code: {src.code}</span>
                  <span className="inline-flex items-center gap-1 rounded bg-[#1b2720] px-2 py-0.5 text-[#d9b27a]">
                    <ShieldCheck className="h-3 w-3" />
                    {src.integration_status}
                  </span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
