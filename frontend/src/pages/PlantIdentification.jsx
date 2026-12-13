import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  AlertTriangle,
  CheckCircle2,
  Cpu,
  HelpCircle,
  MapPin,
  Microscope,
  Send,
  ShieldAlert,
  Sparkles,
  Upload,
} from 'lucide-react'
import IntegrityBanner from '../components/IntegrityBanner'
import {
  createObservation,
  fetchIdentifications,
  fetchModelsEvaluation,
  identifyPlantImage,
  verifyIdentification,
} from '../services/api'

const SCREENING_STYLES = {
  'High-confidence model match': {
    border: 'border-[#8e3333]',
    bg: 'bg-[#2b1414]',
    text: 'text-[#f6b8b8]',
    badge: 'bg-[#5c1f1f] text-[#ffd4d4]',
  },
  'Possible invasive match': {
    border: 'border-[#7c5324]',
    bg: 'bg-[#281d10]',
    text: 'text-[#f2cf9b]',
    badge: 'bg-[#573a17] text-[#ffe1b5]',
  },
  'Uncertain identification': {
    border: 'border-[#615a28]',
    bg: 'bg-[#222011]',
    text: 'text-[#ebe29b]',
    badge: 'bg-[#4b451c] text-[#f7f0b7]',
  },
  'No target invasive match detected': {
    border: 'border-[#336449]',
    bg: 'bg-[#14271d]',
    text: 'text-[#a5e6be]',
    badge: 'bg-[#1d4a32] text-[#b9f3cf]',
  },
  'Unknown or unsupported plant': {
    border: 'border-[#47524c]',
    bg: 'bg-[#181d1a]',
    text: 'text-[#cfd6d1]',
    badge: 'bg-[#2b332f] text-[#e1e6e3]',
  },
}

export default function PlantIdentification({ speciesData, onObservationCreated }) {
  const [activeTab, setActiveTab] = useState('identify')
  const [selectedFile, setSelectedFile] = useState(null)
  const [previewUrl, setPreviewUrl] = useState(null)
  const [latitude, setLatitude] = useState('')
  const [longitude, setLongitude] = useState('')
  const [province, setProvince] = useState('')
  const [notes, setNotes] = useState('')

  const [identifying, setIdentifying] = useState(false)
  const [result, setResult] = useState(null)
  const [identifyError, setIdentifyError] = useState(null)

  const [submittingObs, setSubmittingObs] = useState(false)
  const [obsSuccess, setObsSuccess] = useState(null)
  const [obsSpeciesId, setObsSpeciesId] = useState('')

  const [historyData, setHistoryData] = useState(null)
  const [modelsData, setModelsData] = useState(null)
  const [reviewerName, setReviewerName] = useState('')
  const [reviewNotes, setReviewNotes] = useState('')
  const [verifyingId, setVerifyingId] = useState(null)

  const loadMetadata = useCallback(async () => {
    try {
      const [hist, mods] = await Promise.all([
        fetchIdentifications(20),
        fetchModelsEvaluation(),
      ])
      setHistoryData(hist)
      setModelsData(mods)
    } catch (err) {
      console.error('Failed loading identification metadata', err)
    }
  }, [])

  useEffect(() => {
    loadMetadata()
  }, [loadMetadata])

  useEffect(() => {
    return () => {
      if (previewUrl) {
        URL.revokeObjectURL(previewUrl)
      }
    }
  }, [previewUrl])

  function handleFileChange(file) {
    if (!file) return
    if (previewUrl) URL.revokeObjectURL(previewUrl)
    setSelectedFile(file)
    setPreviewUrl(URL.createObjectURL(file))
    setResult(null)
    setIdentifyError(null)
    setObsSuccess(null)
  }

  async function handleIdentify(e) {
    e.preventDefault()
    if (!selectedFile) {
      setIdentifyError('Please choose a plant photograph (.jpg, .png, .webp) first.')
      return
    }
    setIdentifying(true)
    setIdentifyError(null)
    setObsSuccess(null)
    try {
      const res = await identifyPlantImage(selectedFile, latitude, longitude)
      setResult(res)
      const matchedId = res?.invasive_screening?.matched_species?.id
      setObsSpeciesId(matchedId ? String(matchedId) : '')
      await loadMetadata()
    } catch (err) {
      setIdentifyError(
        err?.response?.data?.detail || err?.message || 'Identification request failed.'
      )
    } finally {
      setIdentifying(false)
    }
  }

  async function handleSubmitObservation() {
    if (!obsSpeciesId) {
      setIdentifyError(
        'Select a target species (or use a matched invasive species) and provide valid Nepal coordinates before submitting.'
      )
      return
    }
    const latNum = Number(latitude)
    const lonNum = Number(longitude)
    if (!latitude || !longitude || Number.isNaN(latNum) || Number.isNaN(lonNum)) {
      setIdentifyError('Valid latitude and longitude coordinates are required to submit an observation.')
      return
    }
    setSubmittingObs(true)
    setIdentifyError(null)
    try {
      const created = await createObservation({
        species_id: Number(obsSpeciesId),
        source_type: 'citizen_report',
        external_record_id: `ai_id_${result?.id || 'manual'}`,
        latitude: latNum,
        longitude: lonNum,
        province_or_district: province.trim() || null,
        notes:
          `AI Identification #${result?.id ?? 'N/A'} (${result?.invasive_screening?.status || 'N/A'}). ` +
          (notes.trim() || ''),
      })
      setObsSuccess(
        `Observation #${created.id} stored for ${created.species_scientific_name} as '${created.verification_status}'.`
      )
      if (onObservationCreated) {
        await onObservationCreated()
      }
    } catch (err) {
      setIdentifyError(
        err?.response?.data?.detail || err?.message || 'Failed to submit observation.'
      )
    } finally {
      setSubmittingObs(false)
    }
  }

  async function handleHumanVerify(id, decision) {
    if (!reviewerName.trim()) {
      setIdentifyError('Enter a reviewer name before recording a human verification decision.')
      return
    }
    setVerifyingId(id)
    setIdentifyError(null)
    try {
      const updated = await verifyIdentification(id, {
        reviewer_name: reviewerName.trim(),
        reviewer_role: 'Botanical / Field Reviewer',
        decision,
        notes: reviewNotes.trim() || null,
      })
      if (result && result.id === id) {
        setResult(updated)
      }
      await loadMetadata()
    } catch (err) {
      setIdentifyError(err?.response?.data?.detail || 'Verification update failed.')
    } finally {
      setVerifyingId(null)
    }
  }

  const evalReport = modelsData?.evaluation_report
  const activeModel = (modelsData?.models || []).find((m) => m.is_active)
  const screeningStatus = result?.invasive_screening?.status
  const style = SCREENING_STYLES[screeningStatus] || SCREENING_STYLES['Unknown or unsupported plant']

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-[#ece9e1] flex items-center gap-2">
            <Microscope className="h-6 w-6 text-[#62b580]" />
            AI Plant Identification &amp; Invasive Screening
          </h1>
          <p className="text-sm text-[#9da89f] mt-1">
            Two-level botanical recognition: 7,806-species PlantCLEF2024 backbone paired with transfer-learning screening for Nepal&apos;s target invasive flora.
          </p>
        </div>

        <div className="flex items-center gap-2 text-xs">
          <span
            className={`rounded-full border px-3 py-1 font-medium ${
              modelsData?.model_ready
                ? 'border-[#34694d] bg-[#162b20] text-[#a5e6be]'
                : 'border-[#5b4827] bg-[#211b11] text-[#e6c38d]'
            }`}
          >
            {modelsData?.model_ready
              ? `Model Ready: ${activeModel?.version_tag || 'v1.0.0'}`
              : 'Model Not Trained / Unavailable'}
          </span>
        </div>
      </div>

      <IntegrityBanner
        title="Botanical Identification Scope & Uncertainty Safeguard"
        message="This system never claims universal identification of all plant species. An 'Unknown or unsupported plant' or 'No target invasive match detected' result NEVER proves that a plant is non-invasive. Human expert verification is required before confirming field occurrences."
      />

      {/* Tabs */}
      <div className="flex flex-wrap gap-2 border-b border-[#24322a] pb-2 text-xs">
        {[
          { id: 'identify', label: 'Identify Plant Image' },
          { id: 'history', label: `Identification History & Human Review (${historyData?.total ?? 0})` },
          { id: 'evaluation', label: 'Model Version, Precision/Recall & Confusion Matrix' },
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

      {identifyError && (
        <div className="rounded-lg border border-[#7c3535] bg-[#2a1515] px-4 py-3 text-xs text-[#f2b5b5] flex items-center gap-2">
          <AlertTriangle className="h-4 w-4 shrink-0" />
          <span>{identifyError}</span>
        </div>
      )}

      {obsSuccess && (
        <div className="rounded-lg border border-[#34694d] bg-[#13291d] px-4 py-3 text-xs text-[#a5e6be] flex items-center gap-2">
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          <span>{obsSuccess}</span>
        </div>
      )}

      {/* Tab 1: Upload & Identify */}
      {activeTab === 'identify' && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          {/* Upload Form */}
          <form
            onSubmit={handleIdentify}
            className="lg:col-span-5 rounded-lg border border-[#26332c] bg-[#161e1a] p-5 space-y-4 text-xs"
          >
            <h2 className="text-sm font-semibold text-[#ece9e1] flex items-center gap-2">
              <Upload className="h-4 w-4 text-[#62b580]" />
              1. Upload Specimen Photograph
            </h2>

            <label className="block rounded-lg border-2 border-dashed border-[#304238] bg-[#111714] p-4 text-center cursor-pointer hover:border-[#4c9a68]">
              <input
                type="file"
                accept="image/*"
                onChange={(e) => handleFileChange(e.target.files?.[0])}
                className="hidden"
              />
              {previewUrl ? (
                <div className="space-y-2">
                  <img
                    src={previewUrl}
                    alt="Uploaded specimen preview"
                    className="mx-auto max-h-64 rounded-md object-contain border border-[#28352e]"
                  />
                  <p className="text-[11px] text-[#9be7b9]">{selectedFile?.name}</p>
                </div>
              ) : (
                <div className="py-8 space-y-1.5 text-[#9da89f]">
                  <Upload className="h-7 w-7 mx-auto text-[#62b580]" />
                  <p className="font-medium text-[#ece9e1]">Click to select a plant image</p>
                  <p className="text-[11px]">JPEG, PNG, or WEBP (leaf, flower, stem, or habit)</p>
                </div>
              )}
            </label>

            <div className="space-y-2 pt-1">
              <p className="text-[11px] font-semibold text-[#b8a88a] flex items-center gap-1.5">
                <MapPin className="h-3.5 w-3.5" />
                Optional Field Location (for Observation Submission)
              </p>
              <div className="grid grid-cols-2 gap-2">
                <input
                  type="number"
                  step="any"
                  placeholder="Latitude (e.g. 27.7172)"
                  value={latitude}
                  onChange={(e) => setLatitude(e.target.value)}
                  className="rounded border border-[#2c3831] bg-[#101512] px-2.5 py-1.5 text-[#ece9e1]"
                />
                <input
                  type="number"
                  step="any"
                  placeholder="Longitude (e.g. 85.3240)"
                  value={longitude}
                  onChange={(e) => setLongitude(e.target.value)}
                  className="rounded border border-[#2c3831] bg-[#101512] px-2.5 py-1.5 text-[#ece9e1]"
                />
              </div>
              <input
                placeholder="Province or District (e.g. Chitwan, Kaski)"
                value={province}
                onChange={(e) => setProvince(e.target.value)}
                className="w-full rounded border border-[#2c3831] bg-[#101512] px-2.5 py-1.5 text-[#ece9e1]"
              />
              <textarea
                rows={2}
                placeholder="Field notes (habitat, road margin, forest edge, etc.)"
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                className="w-full rounded border border-[#2c3831] bg-[#101512] px-2.5 py-1.5 text-[#ece9e1]"
              />
            </div>

            <button
              type="submit"
              disabled={identifying || !selectedFile || !modelsData?.model_ready}
              className="w-full inline-flex items-center justify-center gap-2 rounded-md bg-[#2a6b49] px-4 py-2.5 text-xs font-semibold text-white hover:bg-[#338058] disabled:opacity-50"
            >
              <Sparkles className="h-4 w-4" />
              {identifying ? 'Analyzing Specimen...' : 'Identify & Screen for Invasive Species'}
            </button>
          </form>

          {/* Identification Result */}
          <div className="lg:col-span-7 space-y-4">
            {!result ? (
              <div className="rounded-lg border border-[#26332c] bg-[#161e1a] p-8 text-center text-xs text-[#9da89f] space-y-2">
                <HelpCircle className="h-8 w-8 mx-auto text-[#62b580] opacity-70" />
                <p className="text-sm font-medium text-[#ece9e1]">
                  Upload a plant photo to run two-level AI screening
                </p>
                <p>
                  Results separate general botanical recognition (7,806 PlantCLEF2024 species) from specialized Nepal target invasive screening (*Ageratina adenophora*, *Mikania micrantha*, *Lantana camara*).
                </p>
              </div>
            ) : (
              <div className="space-y-4 text-xs">
                {/* Invasive Screening Card */}
                <div className={`rounded-lg border ${style.border} ${style.bg} p-5 space-y-3`}>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-[10px] uppercase tracking-wider font-semibold text-[#b8a88a] flex items-center gap-1.5">
                      <ShieldAlert className="h-3.5 w-3.5" />
                      Tier 2 — Invasive Species Screening
                    </span>
                    <span className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${style.badge}`}>
                      {result.invasive_screening.status}
                    </span>
                  </div>

                  {result.duplicate_of_image_id && (
                    <div className="rounded border border-[#5b4827] bg-[#211b11] px-3 py-1.5 text-[11px] text-[#e6c38d]">
                      Duplicate image detected (identical SHA-256 to previously uploaded image #{result.duplicate_of_image_id}).
                    </div>
                  )}

                  <p className={`text-xs leading-relaxed ${style.text}`}>
                    {result.invasive_screening.uncertainty_notes}
                  </p>

                  {result.invasive_screening.tier2_probabilities && (
                    <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 pt-1">
                      {Object.entries(result.invasive_screening.tier2_probabilities).map(([cls, prob]) => (
                        <div
                          key={cls}
                          className="rounded border border-white/10 bg-black/25 px-2.5 py-1.5"
                        >
                          <div className="text-[10px] text-[#b6bfb8] truncate">{cls}</div>
                          <div className="text-sm font-semibold text-[#ece9e1]">
                            {(prob * 100).toFixed(1)}%
                          </div>
                        </div>
                      ))}
                    </div>
                  )}

                  <p className="text-[11px] text-[#d9c8aa] border-t border-white/10 pt-2">
                    {result.invasive_screening.safeguard_notice}
                  </p>
                </div>

                {/* Tier 1 General Plant Recognition */}
                <div className="rounded-lg border border-[#26332c] bg-[#161e1a] p-5 space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3 className="text-sm font-semibold text-[#ece9e1]">
                      Tier 1 — General Botanical Recognition
                    </h3>
                    <span className="text-[11px] text-[#9da89f]">
                      Top Confidence:{' '}
                      <strong className="text-[#ece9e1]">
                        {((result.general_recognition.confidence || 0) * 100).toFixed(1)}%
                      </strong>
                    </span>
                  </div>

                  <div className="rounded border border-[#243029] bg-[#121815] p-3 grid grid-cols-1 sm:grid-cols-3 gap-2">
                    <div>
                      <span className="text-[10px] text-[#8fa195] block">Scientific Name</span>
                      <span className="font-semibold italic text-[#ece9e1]">
                        {result.general_recognition.scientific_name}
                      </span>
                    </div>
                    <div>
                      <span className="text-[10px] text-[#8fa195] block">Common Name</span>
                      <span className="text-[#d7dfd9]">
                        {result.general_recognition.common_name || 'Common name unavailable'}
                      </span>
                    </div>
                    <div>
                      <span className="text-[10px] text-[#8fa195] block">Family</span>
                      <span className="text-[#9be7b9]">
                        {result.general_recognition.family || 'Unavailable / Needs Verification'}
                      </span>
                    </div>
                  </div>

                  <div>
                    <p className="text-[11px] font-semibold text-[#b8a88a] mb-1.5">
                      Possible Alternative Matches (Top 5)
                    </p>
                    <div className="space-y-1.5">
                      {(result.general_recognition.alternative_matches || []).map((m, idx) => (
                        <div
                          key={`${m.scientific_name}-${idx}`}
                          className="flex items-center justify-between gap-3 rounded border border-[#222d26] bg-[#121815] px-3 py-1.5"
                        >
                          <div className="truncate">
                            <span className="italic text-[#ece9e1]">{m.scientific_name}</span>
                            <span className="text-[#8fa195]">
                              {' '}
                              &middot; {m.common_name} ({m.family})
                            </span>
                          </div>
                          <span className="font-mono text-[11px] text-[#9be7b9] shrink-0">
                            {(m.confidence * 100).toFixed(1)}%
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>

                  <p className="text-[11px] text-[#89968c]">
                    {result.general_recognition.scope_disclaimer}
                  </p>
                </div>

                {/* Matched Target Species Card + Submit Observation */}
                <div className="rounded-lg border border-[#26332c] bg-[#161e1a] p-5 space-y-3">
                  <h3 className="text-sm font-semibold text-[#ece9e1]">
                    Species Information &amp; Citizen Observation Submission
                  </h3>

                  {result.invasive_screening.matched_species ? (
                    <div className="rounded border border-[#2a3b31] bg-[#121815] p-3 space-y-1">
                      <p className="font-semibold text-[#ece9e1]">
                        {result.invasive_screening.matched_species.common_name} (
                        <em>{result.invasive_screening.matched_species.scientific_name}</em>)
                      </p>
                      <p className="text-[#9da89f]">
                        Family: {result.invasive_screening.matched_species.family} &middot; Native range:{' '}
                        {result.invasive_screening.matched_species.native_region}
                      </p>
                      <p className="text-[#bcc5be]">
                        {result.invasive_screening.matched_species.ecology_summary}
                      </p>
                    </div>
                  ) : (
                    <p className="text-[#9da89f]">
                      No target invasive species auto-selected. If a field botanist identifies a target species, select it below to record an unverified citizen observation.
                    </p>
                  )}

                  <div className="flex flex-wrap items-end gap-3 pt-1">
                    <label className="flex-1 min-w-[200px] space-y-1">
                      <span className="text-[#9da89f]">Target Species for Observation Record</span>
                      <select
                        value={obsSpeciesId}
                        onChange={(e) => setObsSpeciesId(e.target.value)}
                        className="w-full rounded border border-[#2c3831] bg-[#101512] px-2.5 py-1.5 text-[#ece9e1]"
                      >
                        <option value="">-- Select Registered Species --</option>
                        {(speciesData?.items || []).map((sp) => (
                          <option key={sp.id} value={sp.id}>
                            {sp.common_name} ({sp.scientific_name})
                          </option>
                        ))}
                      </select>
                    </label>

                    <button
                      type="button"
                      onClick={handleSubmitObservation}
                      disabled={submittingObs}
                      className="inline-flex items-center gap-1.5 rounded-md border border-[#34694d] bg-[#1f4d36] px-4 py-2 text-xs font-semibold text-[#eef2ec] hover:bg-[#275e42] disabled:opacity-50"
                    >
                      <Send className="h-3.5 w-3.5" />
                      {submittingObs ? 'Submitting...' : 'Submit Observation (Unverified)'}
                    </button>
                  </div>

                  {obsSuccess && (
                    <div className="rounded border border-[#2d6245] bg-[#142c20] p-3 text-xs text-[#a5e6be] flex flex-wrap items-center justify-between gap-2">
                      <span>{obsSuccess}</span>
                      <div className="flex gap-2">
                        <Link to="/distribution-map" className="underline font-medium text-[#ece9e1]">
                          View on Nepal Map &rarr;
                        </Link>
                        <Link to="/climate-analysis" className="underline font-medium text-[#8be0ac]">
                          Climate Suitability &rarr;
                        </Link>
                      </div>
                    </div>
                  )}
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Tab 2: History & Human Verification */}
      {activeTab === 'history' && (
        <div className="space-y-4 text-xs">
          <div className="rounded-lg border border-[#26332c] bg-[#161e1a] p-4 grid grid-cols-1 sm:grid-cols-2 gap-3">
            <label className="space-y-1">
              <span className="text-[#9da89f]">Reviewer Name (for Human Verification)</span>
              <input
                placeholder="e.g. Dr. S. Adhikari"
                value={reviewerName}
                onChange={(e) => setReviewerName(e.target.value)}
                className="w-full rounded border border-[#2c3831] bg-[#101512] px-2.5 py-1.5 text-[#ece9e1]"
              />
            </label>
            <label className="space-y-1">
              <span className="text-[#9da89f]">Verification Evidence Notes</span>
              <input
                placeholder="e.g. Opposite serrated leaves & purple stems visible"
                value={reviewNotes}
                onChange={(e) => setReviewNotes(e.target.value)}
                className="w-full rounded border border-[#2c3831] bg-[#101512] px-2.5 py-1.5 text-[#ece9e1]"
              />
            </label>
          </div>

          {(historyData?.items || []).length === 0 ? (
            <IntegrityBanner
              title="No identification submissions yet"
              message="Upload a plant image in the 'Identify Plant Image' tab to test the two-tier pipeline and store audit records."
            />
          ) : (
            <div className="space-y-3">
              {(historyData?.items || []).map((item) => (
                <div
                  key={item.id}
                  className="rounded-lg border border-[#26332c] bg-[#161e1a] p-4 flex flex-col sm:flex-row gap-4 justify-between"
                >
                  <div className="flex gap-3">
                    <img
                      src={item.image_url}
                      alt={item.filename || 'Plant submission'}
                      className="h-20 w-20 rounded object-cover border border-[#2c3831] shrink-0 bg-[#101512]"
                    />
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-semibold text-[#ece9e1]">
                          ID #{item.id} &middot; {item.filename}
                        </span>
                        <span className="rounded bg-[#1d2a23] px-2 py-0.5 text-[10px] text-[#9be7b9]">
                          {item.invasive_screening.status}
                        </span>
                      </div>
                      <p className="text-[#b8a88a] italic">
                        Tier 1: {item.general_recognition.scientific_name} (
                        {((item.general_recognition.confidence || 0) * 100).toFixed(1)}%)
                      </p>
                      <p className="text-[#8fa195]">
                        Human Verification:{' '}
                        <strong className="text-[#ece9e1]">
                          {item.human_verification.decision}
                        </strong>
                        {item.human_verification.reviewer_name
                          ? ` by ${item.human_verification.reviewer_name}`
                          : ''}
                      </p>
                    </div>
                  </div>

                  <div className="flex flex-wrap sm:flex-col gap-1.5 justify-center shrink-0">
                    <button
                      type="button"
                      disabled={verifyingId === item.id}
                      onClick={() => handleHumanVerify(item.id, 'confirmed')}
                      className="rounded border border-[#34694d] bg-[#1a3829] px-2.5 py-1 text-[11px] text-[#a5e6be] hover:bg-[#224a36]"
                    >
                      Confirm Match
                    </button>
                    <button
                      type="button"
                      disabled={verifyingId === item.id}
                      onClick={() => handleHumanVerify(item.id, 'needs_more_evidence')}
                      className="rounded border border-[#5b4827] bg-[#241e13] px-2.5 py-1 text-[11px] text-[#e6c38d] hover:bg-[#312819]"
                    >
                      Needs More Evidence
                    </button>
                    <button
                      type="button"
                      disabled={verifyingId === item.id}
                      onClick={() => handleHumanVerify(item.id, 'rejected')}
                      className="rounded border border-[#6e3030] bg-[#291414] px-2.5 py-1 text-[11px] text-[#f2b5b5] hover:bg-[#381b1b]"
                    >
                      Reject Match
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Tab 3: Model Version, Precision/Recall & Confusion Matrix */}
      {activeTab === 'evaluation' && (
        <div className="space-y-5 text-xs">
          {!evalReport ? (
            <IntegrityBanner
              title="Evaluation report unavailable"
              message="No model evaluation report is stored yet. Accuracy metrics are never invented."
            />
          ) : (
            <>
              <div className="rounded-lg border border-[#26332c] bg-[#161e1a] p-5 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h2 className="text-base font-semibold text-[#ece9e1] flex items-center gap-2">
                    <Cpu className="h-4 w-4 text-[#62b580]" />
                    {activeModel?.name || 'Active Botanical & IAS Model'} ({evalReport.model_version})
                  </h2>
                  <span className="rounded bg-[#1a3829] px-2.5 py-1 text-[#a5e6be]">
                    License: {evalReport.backbone_license}
                  </span>
                </div>
                <p className="text-[#bcc5be]">{evalReport.tier1_scope_note}</p>

                <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 pt-1">
                  {[
                    ['Test Accuracy', `${(evalReport.test_metrics.accuracy * 100).toFixed(1)}%`],
                    ['Test Macro-F1', `${(evalReport.test_metrics.macro_f1 * 100).toFixed(1)}%`],
                    ['Train / Val / Test', `${evalReport.split_sizes.train} / ${evalReport.split_sizes.val} / ${evalReport.split_sizes.test}`],
                    ['Tier 1 Taxa', evalReport.tier1_supported_species_count],
                    ['OOD Cosine Floor', evalReport.ood_cosine_threshold],
                  ].map(([lbl, val]) => (
                    <div
                      key={lbl}
                      className="rounded border border-[#243029] bg-[#121815] p-3"
                    >
                      <div className="text-[10px] text-[#8fa195]">{lbl}</div>
                      <div className="text-base font-semibold text-[#ece9e1] mt-0.5">{val}</div>
                    </div>
                  ))}
                </div>
              </div>

              {/* Per-Species Precision / Recall Table */}
              <div className="rounded-lg border border-[#26332c] bg-[#161e1a] p-5 space-y-3 overflow-x-auto">
                <h3 className="text-sm font-semibold text-[#ece9e1]">
                  Held-Out Test Split — Per-Class Precision, Recall &amp; F1
                </h3>
                <table className="w-full text-left">
                  <thead className="border-b border-[#24322a] text-[#9da89f] uppercase text-[10px]">
                    <tr>
                      <th className="py-2 pr-4">Class</th>
                      <th className="py-2 px-4">Precision</th>
                      <th className="py-2 px-4">Recall</th>
                      <th className="py-2 px-4">F1-Score</th>
                      <th className="py-2 pl-4">Test Support</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#202a24]">
                    {evalReport.test_metrics.per_species.map((row) => (
                      <tr key={row.class_label}>
                        <td className="py-2 pr-4 font-medium text-[#ece9e1]">{row.class_label}</td>
                        <td className="py-2 px-4 text-[#9be7b9]">{(row.precision * 100).toFixed(1)}%</td>
                        <td className="py-2 px-4 text-[#a5e6be]">{(row.recall * 100).toFixed(1)}%</td>
                        <td className="py-2 px-4 text-[#ece9e1]">{(row.f1_score * 100).toFixed(1)}%</td>
                        <td className="py-2 pl-4 text-[#9da89f]">{row.support}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {/* Confusion Matrix */}
              <div className="rounded-lg border border-[#26332c] bg-[#161e1a] p-5 space-y-3 overflow-x-auto">
                <h3 className="text-sm font-semibold text-[#ece9e1]">
                  Held-Out Test Confusion Matrix (Rows = True, Columns = Predicted)
                </h3>
                <table className="w-full text-center border-collapse">
                  <thead>
                    <tr className="text-[10px] text-[#9da89f] border-b border-[#24322a]">
                      <th className="py-2 px-3 text-left">True \ Pred</th>
                      {evalReport.test_metrics.confusion_matrix_labels.map((lbl) => (
                        <th key={lbl} className="py-2 px-3">{lbl}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#202a24]">
                    {evalReport.test_metrics.confusion_matrix.map((row, rIdx) => (
                      <tr key={evalReport.test_metrics.confusion_matrix_labels[rIdx]}>
                        <td className="py-2 px-3 text-left font-medium text-[#ece9e1]">
                          {evalReport.test_metrics.confusion_matrix_labels[rIdx]}
                        </td>
                        {row.map((val, cIdx) => (
                          <td
                            key={cIdx}
                            className={`py-2 px-3 font-mono ${
                              rIdx === cIdx
                                ? 'bg-[#1a3829] text-[#9be7b9] font-semibold'
                                : val > 0
                                  ? 'bg-[#2b1a1a] text-[#f2b5b5]'
                                  : 'text-[#6c7870]'
                            }`}
                          >
                            {val}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div className="rounded-lg border border-[#26332c] bg-[#161e1a] p-5 space-y-1.5">
                <h3 className="text-sm font-semibold text-[#e6c38d]">Documented Model Limitations</h3>
                <ul className="list-disc list-inside space-y-1 text-[#bcc5be]">
                  {evalReport.limitations.map((lim, i) => (
                    <li key={i}>{lim}</li>
                  ))}
                </ul>
              </div>
            </>
          )}
        </div>
      )}
    </div>
  )
}
