import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { AlertTriangle, ExternalLink, ShieldCheck, X } from 'lucide-react'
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
  const [selectedAlert, setSelectedAlert] = useState(null)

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

            <div className="flex justify-end pt-1">
              <button
                type="button"
                onClick={() => setSelectedAlert(al)}
                className="inline-flex items-center gap-1 rounded border border-[#34694d] bg-[#162b20] px-2.5 py-1 text-[11px] font-medium text-[#9be7b9] hover:bg-[#1d392a]"
              >
                <ExternalLink className="h-3 w-3" />
                Open Alert Details
              </button>
            </div>
          </div>
        ))}
      </div>

      {selectedAlert && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4" role="dialog" aria-modal="true" aria-label="Alert Details">
          <div className="max-w-xl w-full rounded-lg border border-[#34694d] bg-[#131c18] p-5 space-y-4 text-xs shadow-2xl">
            <div className="flex items-start justify-between gap-3">
              <div>
                <span className="font-mono text-[11px] text-[#8be0ac]">{selectedAlert.alert_id}</span>
                <h2 className="text-base font-semibold text-[#ece9e1] mt-0.5">{selectedAlert.title}</h2>
              </div>
              <button
                type="button"
                onClick={() => setSelectedAlert(null)}
                className="rounded p-1 text-[#9da89f] hover:bg-[#1e2c25]"
                aria-label="Close alert details"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="grid grid-cols-2 gap-2 rounded bg-[#0e1512] p-3 border border-[#24322a]">
              <div><span className="text-[#8fa195]">Category:</span> {ALERT_TYPE_LABELS[selectedAlert.alert_type] || selectedAlert.alert_type}</div>
              <div><span className="text-[#8fa195]">Severity:</span> <strong className="uppercase text-amber-300">{selectedAlert.severity}</strong></div>
              <div><span className="text-[#8fa195]">Species:</span> <em>{selectedAlert.species}</em></div>
              <div><span className="text-[#8fa195]">Verification:</span> {selectedAlert.verification_status}</div>
              <div className="col-span-2"><span className="text-[#8fa195]">Location:</span> {selectedAlert.location}</div>
              <div className="col-span-2"><span className="text-[#8fa195]">Supporting Evidence:</span> {selectedAlert.evidence}</div>
            </div>
            <div className="space-y-2 text-[#cbd5ce]">
              <p><strong className="text-[#ece9e1]">Trigger Rationale:</strong> {selectedAlert.reason}</p>
              <p><strong className="text-[#8be0ac]">Suggested Investigation:</strong> {selectedAlert.recommended_action}</p>
              <p><strong className="text-amber-300">Uncertainty Caveat:</strong> {selectedAlert.uncertainty}</p>
            </div>
            <div className="flex flex-wrap justify-between items-center gap-2 pt-2 border-t border-[#24322a]">
              <div className="flex gap-2">
                <Link to="/distribution-map" className="rounded border border-[#2d4537] bg-[#162b20] px-3 py-1.5 text-[#9be7b9]">View Map</Link>
                <Link to="/citizen-reporting" className="rounded border border-[#2d4537] bg-[#162b20] px-3 py-1.5 text-[#9be7b9]">Expert Review Queue</Link>
              </div>
              <button type="button" onClick={() => setSelectedAlert(null)} className="rounded bg-[#26332c] px-3 py-1.5 text-[#ece9e1]">Close</button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
