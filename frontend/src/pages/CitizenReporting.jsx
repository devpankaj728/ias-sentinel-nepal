import { useCallback, useEffect, useState } from 'react'
import {
  AlertTriangle,
  CheckCircle2,
  Compass,
  Lock,
  ShieldCheck,
  Upload,
  Users,
} from 'lucide-react'
import IntegrityBanner from '../components/IntegrityBanner'
import {
  fetchCitizenReports,
  fetchMapBoundaries,
  reviewCitizenReport,
  submitCitizenReport,
} from '../services/api'

export default function CitizenReporting({ speciesData, onReportUpdated }) {
  const [activeTab, setActiveTab] = useState('submit')
  const [speciesChoice, setSpeciesChoice] = useState('')
  const [latitude, setLatitude] = useState('')
  const [longitude, setLongitude] = useState('')
  const [province, setProvince] = useState('')
  const [district, setDistrict] = useState('')
  const [locationDesc, setLocationDesc] = useState('')
  const [observedAt, setObservedAt] = useState('')
  const [notes, setNotes] = useState('')
  const [reporterLabel, setReporterLabel] = useState('')
  const [allowPhotoPublic, setAllowPhotoPublic] = useState(true)
  const [photoFile, setPhotoFile] = useState(null)
  const [photoPreview, setPhotoPreview] = useState(null)

  const [provinces, setProvinces] = useState([])
  const [districts, setDistricts] = useState([])
  const [submitting, setSubmitting] = useState(false)
  const [submitResult, setSubmitResult] = useState(null)
  const [error, setError] = useState(null)

  const [reportsData, setReportsData] = useState(null)
  const [reviewerToken, setReviewerToken] = useState('')
  const [reviewerName, setReviewerName] = useState('')
  const [reviewerRole, setReviewerRole] = useState('Authorized Botanist')
  const [expertNotes, setExpertNotes] = useState('')
  const [correctedSpeciesId, setCorrectedSpeciesId] = useState('')
  const [reviewingId, setReviewingId] = useState(null)

  const loadReports = useCallback(async () => {
    try {
      const res = await fetchCitizenReports()
      setReportsData(res)
    } catch (err) {
      setError(err?.message || 'Failed loading citizen reports.')
    }
  }, [])

  useEffect(() => {
    loadReports()
    Promise.all([fetchMapBoundaries('adm1'), fetchMapBoundaries('adm2')])
      .then(([g1, g2]) => {
        setProvinces([...new Set((g1.features || []).map((f) => f.properties.province_name))].sort())
        setDistricts([...new Set((g2.features || []).map((f) => f.properties.district_name))].sort())
      })
      .catch(() => {})
  }, [loadReports])

  function handleUseMyLocation() {
    setError(null)
    if (!navigator.geolocation) {
      setError('Geolocation is not supported by this browser.')
      return
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setLatitude(pos.coords.latitude.toFixed(5))
        setLongitude(pos.coords.longitude.toFixed(5))
      },
      (geoErr) => {
        setError(`Location permission declined or unavailable: ${geoErr.message}`)
      },
      { enableHighAccuracy: false, timeout: 10000 }
    )
  }

  function handlePhotoChange(file) {
    if (photoPreview) URL.revokeObjectURL(photoPreview)
    setPhotoFile(file || null)
    setPhotoPreview(file ? URL.createObjectURL(file) : null)
  }

  async function handleSubmitReport(e) {
    e.preventDefault()
    setSubmitting(true)
    setError(null)
    setSubmitResult(null)
    try {
      const fd = new FormData()
      fd.append('latitude', latitude)
      fd.append('longitude', longitude)
      if (speciesChoice && speciesChoice !== 'unknown') {
        fd.append('species_id', speciesChoice)
      } else {
        fd.append('reported_species_name', 'Unknown')
      }
      if (province) fd.append('province', province)
      if (district) fd.append('district', district)
      if (locationDesc) fd.append('location_description', locationDesc)
      if (observedAt) fd.append('observed_at', observedAt)
      if (notes) fd.append('notes', notes)
      if (reporterLabel) fd.append('reporter_label', reporterLabel)
      fd.append('allow_photo_public', String(allowPhotoPublic))
      if (photoFile) fd.append('photo', photoFile)

      const created = await submitCitizenReport(fd)
      setSubmitResult(created)
      setNotes('')
      setLocationDesc('')
      setPhotoFile(null)
      if (photoPreview) URL.revokeObjectURL(photoPreview)
      setPhotoPreview(null)
      await loadReports()
      if (onReportUpdated) await onReportUpdated()
    } catch (err) {
      setError(err?.response?.data?.detail || err?.message || 'Report submission failed.')
    } finally {
      setSubmitting(false)
    }
  }

  async function handleExpertReview(reportId, decision) {
    if (!reviewerToken.trim() || !reviewerName.trim()) {
      setError('Authorized reviewer token and reviewer name are required to verify or reject reports.')
      return
    }
    setReviewingId(reportId)
    setError(null)
    try {
      await reviewCitizenReport(
        reportId,
        {
          decision,
          reviewer_name: reviewerName.trim(),
          reviewer_role: reviewerRole.trim() || 'Authorized Reviewer',
          corrected_species_id: correctedSpeciesId ? Number(correctedSpeciesId) : null,
          expert_notes: expertNotes.trim() || null,
        },
        reviewerToken.trim()
      )
      await loadReports()
      if (onReportUpdated) await onReportUpdated()
    } catch (err) {
      setError(err?.response?.data?.detail || err?.message || 'Verification action failed.')
    } finally {
      setReviewingId(null)
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-[#ece9e1] flex items-center gap-2">
          <Users className="h-6 w-6 text-[#62b580]" />
          Citizen Field Reporting &amp; Expert Verification
        </h1>
        <p className="text-sm text-[#9da89f] mt-1">
          Submit geotagged invasive plant sightings across Nepal. All citizen reports are strictly labeled unverified until reviewed by an authorized expert.
        </p>
      </div>

      <IntegrityBanner
        title="Privacy, Security & Verification Separation"
        message="Personal reporter identifiers are masked on public endpoints, coordinates are precision-rounded for public display, and ordinary users cannot mark their own reports as expert verified."
      />

      <div className="flex flex-wrap gap-2 border-b border-[#24322a] pb-2 text-xs">
        <button
          type="button"
          onClick={() => setActiveTab('submit')}
          className={`rounded-md px-3 py-1.5 font-medium ${
            activeTab === 'submit'
              ? 'bg-[#1b3a2b] text-[#a5e6be] border border-[#34694d]'
              : 'bg-[#151c18] text-[#9da89f] border border-[#24322a]'
          }`}
        >
          Submit Citizen Report
        </button>
        <button
          type="button"
          onClick={() => setActiveTab('review')}
          className={`rounded-md px-3 py-1.5 font-medium ${
            activeTab === 'review'
              ? 'bg-[#1b3a2b] text-[#a5e6be] border border-[#34694d]'
              : 'bg-[#151c18] text-[#9da89f] border border-[#24322a]'
          }`}
        >
          Reports &amp; Expert Verification Queue ({reportsData?.total ?? 0})
        </button>
      </div>

      {error && (
        <div className="rounded-lg border border-[#7c3535] bg-[#2a1515] px-4 py-3 text-xs text-[#f2b5b5] flex items-center gap-2">
          <AlertTriangle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {submitResult && (
        <div className="rounded-lg border border-[#34694d] bg-[#13291d] px-4 py-3 text-xs text-[#a5e6be] space-y-1">
          <div className="flex items-center gap-2 font-semibold">
            <CheckCircle2 className="h-4 w-4 shrink-0" />
            <span>
              Report Submitted — Reference ID: <span className="font-mono text-white">{submitResult.report_ref}</span>
            </span>
          </div>
          <p>
            Status: <strong>{submitResult.verification_status}</strong> &middot; Location: {submitResult.location_summary}
          </p>
        </div>
      )}

      {activeTab === 'submit' && (
        <form
          onSubmit={handleSubmitReport}
          className="rounded-lg border border-[#26332c] bg-[#161e1a] p-5 space-y-4 text-xs"
        >
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <label className="space-y-1">
              <span className="text-[#9da89f]">Plant Species or Unknown *</span>
              <select
                required
                value={speciesChoice}
                onChange={(e) => setSpeciesChoice(e.target.value)}
                className="w-full rounded border border-[#2c3831] bg-[#101512] px-2.5 py-2 text-[#ece9e1]"
              >
                <option value="">-- Select Species or Unknown --</option>
                <option value="unknown">Unknown / Unsure (Needs Expert ID)</option>
                {(speciesData?.items || []).map((sp) => (
                  <option key={sp.id} value={sp.id}>
                    {sp.common_name} ({sp.scientific_name})
                  </option>
                ))}
              </select>
            </label>

            <label className="space-y-1">
              <span className="text-[#9da89f]">Observation Date</span>
              <input
                type="date"
                value={observedAt}
                onChange={(e) => setObservedAt(e.target.value)}
                className="w-full rounded border border-[#2c3831] bg-[#101512] px-2.5 py-2 text-[#ece9e1]"
              />
            </label>

            <div className="space-y-1">
              <div className="flex items-center justify-between">
                <span className="text-[#9da89f]">Coordinates (WGS84) *</span>
                <button
                  type="button"
                  onClick={handleUseMyLocation}
                  className="inline-flex items-center gap-1 text-[11px] text-[#9be7b9] hover:underline"
                >
                  <Compass className="h-3 w-3" /> Use Current Location (with Permission)
                </button>
              </div>
              <div className="grid grid-cols-2 gap-2">
                <input
                  required
                  type="number"
                  step="any"
                  placeholder="Latitude (e.g. 27.68)"
                  value={latitude}
                  onChange={(e) => setLatitude(e.target.value)}
                  className="rounded border border-[#2c3831] bg-[#101512] px-2.5 py-2 text-[#ece9e1]"
                />
                <input
                  required
                  type="number"
                  step="any"
                  placeholder="Longitude (e.g. 84.43)"
                  value={longitude}
                  onChange={(e) => setLongitude(e.target.value)}
                  className="rounded border border-[#2c3831] bg-[#101512] px-2.5 py-2 text-[#ece9e1]"
                />
              </div>
            </div>

            <div className="grid grid-cols-2 gap-2">
              <label className="space-y-1">
                <span className="text-[#9da89f]">Province (Optional auto-detect)</span>
                <select
                  value={province}
                  onChange={(e) => setProvince(e.target.value)}
                  className="w-full rounded border border-[#2c3831] bg-[#101512] px-2.5 py-2 text-[#ece9e1]"
                >
                  <option value="">Auto-detect from GPS</option>
                  {provinces.map((p) => (
                    <option key={p} value={p}>{p}</option>
                  ))}
                </select>
              </label>
              <label className="space-y-1">
                <span className="text-[#9da89f]">District (Optional auto-detect)</span>
                <select
                  value={district}
                  onChange={(e) => setDistrict(e.target.value)}
                  className="w-full rounded border border-[#2c3831] bg-[#101512] px-2.5 py-2 text-[#ece9e1]"
                >
                  <option value="">Auto-detect from GPS</option>
                  {districts.map((d) => (
                    <option key={d} value={d}>{d}</option>
                  ))}
                </select>
              </label>
            </div>

            <label className="space-y-1">
              <span className="text-[#9da89f]">General Habitat / Landmark (Avoid private home addresses)</span>
              <input
                placeholder="e.g. Highway embankment near forest margin"
                value={locationDesc}
                onChange={(e) => setLocationDesc(e.target.value)}
                className="w-full rounded border border-[#2c3831] bg-[#101512] px-2.5 py-2 text-[#ece9e1]"
              />
            </label>

            <label className="space-y-1">
              <span className="text-[#9da89f]">Observer Alias (Masked publicly)</span>
              <input
                placeholder="Optional name or initials"
                value={reporterLabel}
                onChange={(e) => setReporterLabel(e.target.value)}
                className="w-full rounded border border-[#2c3831] bg-[#101512] px-2.5 py-2 text-[#ece9e1]"
              />
            </label>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 items-start">
            <label className="space-y-1 block">
              <span className="text-[#9da89f]">Field Notes</span>
              <textarea
                rows={3}
                placeholder="Patch density, flower color, roadside/riverbank proximity..."
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                className="w-full rounded border border-[#2c3831] bg-[#101512] px-2.5 py-2 text-[#ece9e1]"
              />
            </label>

            <div className="space-y-2">
              <span className="text-[#9da89f] block">Plant Photograph (Optional, &le; 10 MB)</span>
              <input
                type="file"
                accept=".jpg,.jpeg,.png,.webp"
                onChange={(e) => handlePhotoChange(e.target.files?.[0])}
                className="block w-full rounded border border-[#2c3831] bg-[#101512] px-2.5 py-1.5 text-[#ece9e1]"
              />
              {photoPreview && (
                <img
                  src={photoPreview}
                  alt="Report preview"
                  className="max-h-36 rounded border border-[#28352e] object-contain"
                />
              )}
              <label className="inline-flex items-center gap-2 text-[#bcc5be]">
                <input
                  type="checkbox"
                  checked={allowPhotoPublic}
                  onChange={(e) => setAllowPhotoPublic(e.target.checked)}
                />
                Permit displaying photograph publicly on monitoring map
              </label>
            </div>
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="inline-flex items-center gap-2 rounded-md bg-[#2a6b49] px-5 py-2.5 text-xs font-semibold text-white hover:bg-[#338058] disabled:opacity-50"
          >
            <Upload className="h-4 w-4" />
            {submitting ? 'Submitting Unverified Report...' : 'Submit Citizen Field Report'}
          </button>
        </form>
      )}

      {activeTab === 'review' && (
        <div className="space-y-5 text-xs">
          {/* Authorized Reviewer Credentials */}
          <div className="rounded-lg border border-[#3a4a3f] bg-[#141f19] p-4 space-y-3">
            <div className="flex items-center gap-2 font-semibold text-[#ece9e1]">
              <Lock className="h-4 w-4 text-[#d98a2b]" />
              Authorized Expert Verification Controls
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-2">
              <input
                type="password"
                placeholder="Reviewer Auth Token *"
                value={reviewerToken}
                onChange={(e) => setReviewerToken(e.target.value)}
                className="rounded border border-[#2c3831] bg-[#101512] px-2.5 py-1.5 text-[#ece9e1]"
              />
              <input
                placeholder="Reviewer Name *"
                value={reviewerName}
                onChange={(e) => setReviewerName(e.target.value)}
                className="rounded border border-[#2c3831] bg-[#101512] px-2.5 py-1.5 text-[#ece9e1]"
              />
              <input
                placeholder="Reviewer Role"
                value={reviewerRole}
                onChange={(e) => setReviewerRole(e.target.value)}
                className="rounded border border-[#2c3831] bg-[#101512] px-2.5 py-1.5 text-[#ece9e1]"
              />
              <select
                value={correctedSpeciesId}
                onChange={(e) => setCorrectedSpeciesId(e.target.value)}
                className="rounded border border-[#2c3831] bg-[#101512] px-2.5 py-1.5 text-[#ece9e1]"
              >
                <option value="">Optional: Correct Species To...</option>
                {(speciesData?.items || []).map((sp) => (
                  <option key={sp.id} value={sp.id}>
                    {sp.scientific_name}
                  </option>
                ))}
              </select>
              <input
                placeholder="Expert review notes"
                value={expertNotes}
                onChange={(e) => setExpertNotes(e.target.value)}
                className="rounded border border-[#2c3831] bg-[#101512] px-2.5 py-1.5 text-[#ece9e1]"
              />
            </div>
          </div>

          {(reportsData?.items || []).length === 0 ? (
            <IntegrityBanner
              title="No citizen field reports submitted yet"
              message="Submit a field sighting in the 'Submit Citizen Report' tab to populate the verification queue."
            />
          ) : (
            <div className="space-y-3">
              {(reportsData?.items || []).map((rep) => (
                <div
                  key={rep.id}
                  className="rounded-lg border border-[#26332c] bg-[#161e1a] p-4 flex flex-col lg:flex-row gap-4 justify-between"
                >
                  <div className="flex gap-3">
                    {rep.photo_url ? (
                      <img
                        src={rep.photo_url}
                        alt={rep.report_ref}
                        className="h-20 w-20 rounded object-cover border border-[#2c3831] shrink-0"
                      />
                    ) : (
                      <div className="h-20 w-20 rounded border border-[#2c3831] bg-[#101512] flex items-center justify-center text-[10px] text-[#738579] shrink-0 text-center px-1">
                        {rep.has_photo ? 'Photo Restricted' : 'No Photo'}
                      </div>
                    )}

                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-mono font-semibold text-[#ece9e1]">{rep.report_ref}</span>
                        <span
                          className={`rounded px-2 py-0.5 text-[10px] font-medium ${
                            rep.verification_status === 'approved'
                              ? 'bg-[#1f4d36] text-[#9be7b9]'
                              : rep.verification_status === 'rejected'
                                ? 'bg-[#331b1b] text-[#f2b5b5]'
                                : 'bg-[#2a2012] text-[#eab66e]'
                          }`}
                        >
                          {rep.verification_status}
                        </span>
                      </div>
                      <p className="text-[#ece9e1]">
                        <strong>{rep.reported_common_name}</strong> (<em>{rep.reported_species_name}</em>)
                      </p>
                      <p className="text-[#9da89f]">
                        {rep.location_summary} ({rep.latitude}, {rep.longitude}) &middot; Observer: {rep.reporter_display}
                      </p>
                      {rep.nearest_protected_area && (
                        <p className="text-[#9be7b9]">
                          Nearest PA: {rep.nearest_protected_area.name} ({rep.nearest_protected_area.distance_km} km)
                        </p>
                      )}
                      {rep.field_notes && <p className="text-[#bcc5be]">Notes: {rep.field_notes}</p>}
                      {rep.review_history?.length > 0 && (
                        <div className="pt-1 text-[11px] text-[#8fa195]">
                          Latest review: <strong>{rep.review_history[0].decision}</strong> by{' '}
                          {rep.review_history[0].reviewer_name}
                          {rep.review_history[0].evidence_notes
                            ? ` — "${rep.review_history[0].evidence_notes}"`
                            : ''}
                        </div>
                      )}
                    </div>
                  </div>

                  <div className="flex flex-wrap lg:flex-col gap-1.5 justify-center shrink-0">
                    <button
                      type="button"
                      disabled={reviewingId === rep.id}
                      onClick={() => handleExpertReview(rep.id, 'approve')}
                      className="inline-flex items-center gap-1 rounded border border-[#34694d] bg-[#1a3829] px-2.5 py-1 text-[11px] text-[#a5e6be] hover:bg-[#224a36]"
                    >
                      <ShieldCheck className="h-3 w-3" /> Approve
                    </button>
                    <button
                      type="button"
                      disabled={reviewingId === rep.id}
                      onClick={() => handleExpertReview(rep.id, 'correct_identification')}
                      className="rounded border border-[#3c5c6b] bg-[#16262e] px-2.5 py-1 text-[11px] text-[#a8dcf2] hover:bg-[#1e333d]"
                    >
                      Correct ID &amp; Approve
                    </button>
                    <button
                      type="button"
                      disabled={reviewingId === rep.id}
                      onClick={() => handleExpertReview(rep.id, 'request_more_info')}
                      className="rounded border border-[#5b4827] bg-[#241e13] px-2.5 py-1 text-[11px] text-[#e6c38d] hover:bg-[#312819]"
                    >
                      Request Info
                    </button>
                    <button
                      type="button"
                      disabled={reviewingId === rep.id}
                      onClick={() => handleExpertReview(rep.id, 'reject')}
                      className="rounded border border-[#6e3030] bg-[#291414] px-2.5 py-1 text-[11px] text-[#f2b5b5] hover:bg-[#381b1b]"
                    >
                      Reject
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  )
}
