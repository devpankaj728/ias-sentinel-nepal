import { useEffect, useState } from 'react'
import { FileDown, FileSpreadsheet, FileText } from 'lucide-react'
import IntegrityBanner from '../components/IntegrityBanner'
import { fetchClimateScenarios, fetchReportsCatalog, getReportExportUrl } from '../services/api'

export default function ReportsDownloads() {
  const [catalog, setCatalog] = useState(null)
  const [scenarios, setScenarios] = useState([])
  const [scenarioKey, setScenarioKey] = useState('ssp370__2041-2070')
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    Promise.all([fetchReportsCatalog(), fetchClimateScenarios()])
      .then(([cat, sc]) => {
        setCatalog(cat)
        setScenarios(sc?.future_scenarios || [])
      })
      .finally(() => setLoading(false))
  }, [])

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-[#ece9e1] flex items-center gap-2">
          <FileDown className="h-6 w-6 text-[#62b580]" />
          Reports &amp; Scientific Downloads
        </h1>
        <p className="text-sm text-[#9da89f] mt-1">
          Generate reproducible CSV datasets and formatted PDF scientific reports directly from live SQLite records and Phase 5 climate/suitability outputs.
        </p>
      </div>

      <IntegrityBanner
        title="Report Provenance & Limitations Standard"
        message={
          catalog?.disclaimer ||
          'Every exported CSV and PDF embeds data sources, processing methodology, UTC generation timestamp, and mandatory scientific limitations.'
        }
      />

      <div className="rounded-lg border border-[#26332c] bg-[#161e1a] p-4 flex flex-wrap items-center justify-between gap-4">
        <div>
          <label className="block text-[11px] uppercase tracking-wider text-[#8fa195] mb-1">
            Scenario Context (Applied to District Priority &amp; Scenario Reports)
          </label>
          <select
            value={scenarioKey}
            onChange={(e) => setScenarioKey(e.target.value)}
            className="rounded bg-[#0e1512] border border-[#2d3d33] px-3 py-2 text-xs text-[#ece9e1]"
            aria-label="Select scenario for report generation"
          >
            {scenarios.map((sc) => (
              <option key={sc.scenario_key} value={sc.scenario_key}>
                {sc.ssp_label} ({sc.period})
              </option>
            ))}
          </select>
        </div>
        <div className="text-xs text-[#9da89f]">
          Supported export formats: <strong className="text-[#8be0ac]">CSV (UTF-8)</strong> &amp;{' '}
          <strong className="text-[#8be0ac]">PDF (A4 Landscape)</strong>
        </div>
      </div>

      {loading && <div className="text-xs text-[#9da89f]">Loading reproducible report templates...</div>}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {(catalog?.reports || []).map((rep) => (
          <div key={rep.report_type} className="rounded-lg border border-[#26332c] bg-[#161e1a] p-5 flex flex-col justify-between gap-4">
            <div className="space-y-2">
              <div className="text-sm font-semibold text-[#ece9e1]">{rep.title}</div>
              <p className="text-xs text-[#bcc5be]">{rep.description}</p>
              <div className="rounded bg-[#121815] border border-[#243029] p-2.5 text-[11px] space-y-1 text-[#9da89f]">
                <div><strong className="text-[#cbd5ce]">Sources:</strong> {rep.sources}</div>
                <div><strong className="text-[#cbd5ce]">Method:</strong> {rep.method}</div>
              </div>
            </div>

            <div className="flex flex-wrap gap-2 pt-1">
              <a
                href={getReportExportUrl(rep.report_type, 'csv', scenarioKey)}
                download
                className="inline-flex items-center gap-1.5 rounded border border-[#34694d] bg-[#1f4d36] px-3 py-1.5 text-xs font-medium text-[#eef2ec] hover:bg-[#275e42]"
              >
                <FileSpreadsheet className="h-3.5 w-3.5" />
                Download CSV
              </a>
              <a
                href={getReportExportUrl(rep.report_type, 'pdf', scenarioKey)}
                download
                className="inline-flex items-center gap-1.5 rounded border border-[#4a422b] bg-[#292213] px-3 py-1.5 text-xs font-medium text-[#f2d08b] hover:bg-[#382f1b]"
              >
                <FileText className="h-3.5 w-3.5" />
                Download PDF
              </a>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
