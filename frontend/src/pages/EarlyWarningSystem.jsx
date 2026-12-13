import { useEffect, useState } from 'react'
import { AlertTriangle, ShieldCheck } from 'lucide-react'
import IntegrityBanner from '../components/IntegrityBanner'
import { fetchClimateScenarios, fetchEarlyWarningAlerts } from '../services/api'

const ALERT_TYPE_LABELS = {
  newly_verified_invasive_occurrence: 'Newly Verified Invasive Occurrence',
  new_unverified_citizen_report: 'New Unverified Citizen Report',
  increase_in_experimental_suitability: 'Experimental Suitability Increase',
  potentially_newly_suitable_district: 'Potentially Newly Suitable District',
  protected_area_monitoring_gap: 'Protected-Area Monitoring Gap',
  significant_environmental_data_gap: 'Significant Environmental Data Gap',
}

export default function EarlyWarningSystem() {
  const [scenarios, setScenarios] = useState([])
  const [scenarioKey, setScenarioKey] = useState('ssp370__2041-2070')
  const [alertType, setAlertType] = useState('')
  const [severity, setSeverity] = useState('')
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    fetchClimateScenarios()
      .then((res) => setScenarios(res?.future_scenarios || []))
      .catch(() => {})
  }, [])

  useEffect(() => {
    setLoading(true)
    fetchEarlyWarningAlerts({
      scenario_key: scenarioKey,
      ...(alertType ? { alert_type: alertType } : {}),
      ...(severity ? { severity } : {}),
    })
      .then(setData)
      .finally(() => setLoading(false))
  }, [scenarioKey, alertType, severity])

  const counts = data?.counts_by_type || {}

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-[#ece9e1] flex items-center gap-2">
          <AlertTriangle className="h-6 w-6 text-amber-400" />
          Early Warning System
        </h1>
        <p className="text-sm text-[#9da89f] mt-1">
          Evidence-backed monitoring alerts synthesizing verified protected-area records, pending citizen reports, CMIP6 suitability shifts, surveillance gaps, and data limitations.
        </p>
      </div>

      <IntegrityBanner
        title="Evidence & Verification Safeguard"
        message={
          data?.disclaimer ||
          'Monitoring alerts separate verified field records from unverified citizen reports and exploratory CMIP6 scenario projections. Never treat model alerts as confirmed species spread.'
        }
      />

      {/* Category summary */}
      <div className="grid grid-cols-2 lg:grid-cols-3 gap-3 text-xs">
        {Object.entries(ALERT_TYPE_LABELS).map(([k, label]) => (
          <button
            key={k}
            type="button"
            onClick={() => setAlertType(alertType === k ? '' : k)}
            className={`rounded-lg border p-3 text-left transition ${
              alertType === k
                ? 'border-[#3d7c58] bg-[#1a2b22]'
                : 'border-[#26332c] bg-[#161e1a] hover:border-[#374a40]'
            }`}
          >
            <div className="text-[#8fa195] text-[11px]">{label}</div>
            <div className="text-xl font-semibold text-[#ece9e1] mt-1">{counts[k] ?? 0}</div>
          </button>
        ))}
      </div>

      <div className="rounded-lg border border-[#26332c] bg-[#161e1a] p-4 grid grid-cols-1 md:grid-cols-3 gap-4">
        <div>
          <label className="block text-[11px] text-[#8fa195] uppercase mb-1">Scenario Horizon</label>
          <select value={scenarioKey} onChange={(e) => setScenarioKey(e.target.value)} className="w-full rounded bg-[#0e1512] border border-[#2d3d33] px-3 py-2 text-xs text-[#ece9e1]">
            {scenarios.map((sc) => (
              <option key={sc.scenario_key} value={sc.scenario_key}>{sc.ssp_label} ({sc.period})</option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-[11px] text-[#8fa195] uppercase mb-1">Alert Type</label>
          <select value={alertType} onChange={(e) => setAlertType(e.target.value)} className="w-full rounded bg-[#0e1512] border border-[#2d3d33] px-3 py-2 text-xs text-[#ece9e1]">
            <option value="">All 6 Alert Categories</option>
            {Object.entries(ALERT_TYPE_LABELS).map(([k, label]) => (
              <option key={k} value={k}>{label}</option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-[11px] text-[#8fa195] uppercase mb-1">Severity Filter</label>
          <select value={severity} onChange={(e) => setSeverity(e.target.value)} className="w-full rounded bg-[#0e1512] border border-[#2d3d33] px-3 py-2 text-xs text-[#ece9e1]">
            <option value="">All Severities</option>
            <option value="high">High</option>
            <option value="medium">Medium</option>
            <option value="low">Low</option>
          </select>
        </div>
      </div>

      {loading && <div className="text-xs text-[#9da89f]">Evaluating evidence-backed monitoring alerts...</div>}

      <div className="space-y-3">
        {(data?.alerts || []).map((al) => (
          <div key={al.alert_id} className="rounded-lg border border-[#26332c] bg-[#161e1a] p-4 space-y-2 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <span
                  className={`rounded px-2 py-0.5 text-[10px] font-semibold uppercase ${
                    al.severity === 'high'
                      ? 'bg-red-950/60 text-red-300 border border-red-800/60'
                      : al.severity === 'medium'
                      ? 'bg-amber-950/60 text-amber-300 border border-amber-800/60'
                      : 'bg-sky-950/60 text-sky-300 border border-sky-800/60'
                  }`}
                >
                  {al.severity}
                </span>
                <span className="text-[#8be0ac] font-medium">
                  {ALERT_TYPE_LABELS[al.alert_type] || al.alert_type}
                </span>
              </div>
              <span className="text-[#8fa195] font-mono text-[11px]">{al.alert_id} • {al.date}</span>
            </div>

            <div className="text-sm font-semibold text-[#ece9e1]">{al.title}</div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-2 text-[11px] text-[#cbd5ce]">
              <div><span className="text-[#8fa195]">Location:</span> {al.location}</div>
              <div><span className="text-[#8fa195]">Species:</span> <em>{al.species}</em></div>
              <div><span className="text-[#8fa195]">Evidence:</span> {al.evidence}</div>
              <div className="flex items-center gap-1">
                <ShieldCheck className="h-3.5 w-3.5 text-[#62b580]" />
                <span className="text-[#8fa195]">Verification:</span> {al.verification_status}
              </div>
            </div>

            <div className="text-[11px] text-[#cbd5ce] bg-[#121815] rounded p-2 space-y-1">
              <div><strong className="text-[#ece9e1]">Reason:</strong> {al.reason}</div>
              <div><strong className="text-[#8be0ac]">Recommended Monitoring Action:</strong> {al.recommended_action}</div>
              <div><strong className="text-amber-300">Uncertainty:</strong> {al.uncertainty}</div>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
