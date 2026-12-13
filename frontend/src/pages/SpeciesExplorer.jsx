import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Eye, Plus, Sprout, X } from 'lucide-react'
import { createSpecies, fetchSpeciesProfile } from '../services/api'
import IntegrityBanner from '../components/IntegrityBanner'

const INITIAL_FORM = {
  slug: '',
  common_name: '',
  nepali_name: '',
  scientific_name: '',
  family: '',
  gbif_taxon_key: '',
  inat_taxon_id: '',
  is_target_invasive: true,
  priority_tier: 'expansion_candidate',
  native_region: '',
  ecology_summary: '',
  habitat_notes: '',
  metadata_source: '',
}

export default function SpeciesExplorer({ speciesData, onRefresh }) {
  const [filterTarget, setFilterTarget] = useState(false)
  const [showForm, setShowForm] = useState(false)
  const [form, setForm] = useState(INITIAL_FORM)
  const [submitting, setSubmitting] = useState(false)
  const [formError, setFormError] = useState(null)
  const [dossier, setDossier] = useState(null)
  const [loadingDossier, setLoadingDossier] = useState(false)

  async function handleOpenDossier(slug) {
    setLoadingDossier(true)
    try {
      const prof = await fetchSpeciesProfile(slug)
      setDossier(prof)
    } finally {
      setLoadingDossier(false)
    }
  }

  const items = (speciesData?.items || []).filter((item) =>
    filterTarget ? item.is_target_invasive : true
  )

  async function handleSubmit(e) {
    e.preventDefault()
    setSubmitting(true)
    setFormError(null)
    try {
      const payload = {
        ...form,
        nepali_name: form.nepali_name.trim() || null,
        native_region: form.native_region.trim() || null,
        ecology_summary: form.ecology_summary.trim() || null,
        habitat_notes: form.habitat_notes.trim() || null,
        gbif_taxon_key: form.gbif_taxon_key ? Number(form.gbif_taxon_key) : null,
        inat_taxon_id: form.inat_taxon_id ? Number(form.inat_taxon_id) : null,
      }
      await createSpecies(payload)
      setForm(INITIAL_FORM)
      setShowForm(false)
      await onRefresh()
    } catch (err) {
      const detail = err?.response?.data?.detail
      setFormError(typeof detail === 'string' ? detail : 'Failed to register species.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-[#ece9e1] flex items-center gap-2">
            <Sprout className="h-6 w-6 text-[#62b580]" />
            Invasive Species Explorer
          </h1>
          <p className="text-sm text-[#9da89f] mt-1">
            Extensible SQLite taxonomic registry. Additional invasive species can be registered without modifying database schema.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setFilterTarget((v) => !v)}
            className={`rounded-md border px-3 py-1.5 text-xs font-medium ${
              filterTarget
                ? 'border-[#4c9a68] bg-[#1b3b2a] text-[#a5e6be]'
                : 'border-[#2c3831] bg-[#161e1a] text-[#bcc5be]'
            }`}
          >
            {filterTarget ? 'Showing: Target Invasive Only' : 'Showing: All Registered'}
          </button>
          <button
            type="button"
            onClick={() => setShowForm((v) => !v)}
            className="inline-flex items-center gap-1.5 rounded-md border border-[#34694d] bg-[#1f4d36] px-3 py-1.5 text-xs font-medium text-[#eef2ec] hover:bg-[#275e42]"
          >
            {showForm ? <X className="h-3.5 w-3.5" /> : <Plus className="h-3.5 w-3.5" />}
            {showForm ? 'Close Form' : 'Add Species'}
          </button>
        </div>
      </div>

      <IntegrityBanner
        title="Occurrence & Elevation Data Status"
        message={
          speciesData?.data_note ||
          'Taxonomic identifiers are verified; observation counts will remain 0 (Data unavailable) until Phase 3 GBIF/iNaturalist ingestion.'
        }
      />

      {showForm && (
        <form
          onSubmit={handleSubmit}
          className="rounded-lg border border-[#335241] bg-[#151e19] p-5 space-y-4"
        >
          <h2 className="text-sm font-semibold text-[#ece9e1]">
            Register Additional Plant Species
          </h2>
          {formError && (
            <div className="rounded border border-[#7c3535] bg-[#2a1515] px-3 py-2 text-xs text-[#f2b5b5]">
              {formError}
            </div>
          )}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3 text-xs">
            <label className="space-y-1">
              <span className="text-[#9da89f]">Slug (lowercase-hyphen) *</span>
              <input
                required
                pattern="^[a-z0-9-]+$"
                placeholder="e.g. chromolaena-odorata"
                value={form.slug}
                onChange={(e) => setForm({ ...form, slug: e.target.value })}
                className="w-full rounded border border-[#2c3831] bg-[#101512] px-2.5 py-1.5 text-[#ece9e1]"
              />
            </label>
            <label className="space-y-1">
              <span className="text-[#9da89f]">Common Name *</span>
              <input
                required
                placeholder="e.g. Siam weed"
                value={form.common_name}
                onChange={(e) => setForm({ ...form, common_name: e.target.value })}
                className="w-full rounded border border-[#2c3831] bg-[#101512] px-2.5 py-1.5 text-[#ece9e1]"
              />
            </label>
            <label className="space-y-1">
              <span className="text-[#9da89f]">Scientific Name *</span>
              <input
                required
                placeholder="e.g. Chromolaena odorata"
                value={form.scientific_name}
                onChange={(e) => setForm({ ...form, scientific_name: e.target.value })}
                className="w-full rounded border border-[#2c3831] bg-[#101512] px-2.5 py-1.5 text-[#ece9e1]"
              />
            </label>
            <label className="space-y-1">
              <span className="text-[#9da89f]">Family *</span>
              <input
                required
                placeholder="e.g. Asteraceae"
                value={form.family}
                onChange={(e) => setForm({ ...form, family: e.target.value })}
                className="w-full rounded border border-[#2c3831] bg-[#101512] px-2.5 py-1.5 text-[#ece9e1]"
              />
            </label>
            <label className="space-y-1">
              <span className="text-[#9da89f]">Nepali Name</span>
              <input
                placeholder="Optional local name"
                value={form.nepali_name}
                onChange={(e) => setForm({ ...form, nepali_name: e.target.value })}
                className="w-full rounded border border-[#2c3831] bg-[#101512] px-2.5 py-1.5 text-[#ece9e1]"
              />
            </label>
            <label className="space-y-1">
              <span className="text-[#9da89f]">Taxonomic Source Citation *</span>
              <input
                required
                placeholder="e.g. GBIF Backbone Taxonomy"
                value={form.metadata_source}
                onChange={(e) => setForm({ ...form, metadata_source: e.target.value })}
                className="w-full rounded border border-[#2c3831] bg-[#101512] px-2.5 py-1.5 text-[#ece9e1]"
              />
            </label>
            <label className="space-y-1">
              <span className="text-[#9da89f]">GBIF TaxonKey</span>
              <input
                type="number"
                placeholder="e.g. 3106760"
                value={form.gbif_taxon_key}
                onChange={(e) => setForm({ ...form, gbif_taxon_key: e.target.value })}
                className="w-full rounded border border-[#2c3831] bg-[#101512] px-2.5 py-1.5 text-[#ece9e1]"
              />
            </label>
            <label className="space-y-1">
              <span className="text-[#9da89f]">iNaturalist Taxon ID</span>
              <input
                type="number"
                placeholder="e.g. 159994"
                value={form.inat_taxon_id}
                onChange={(e) => setForm({ ...form, inat_taxon_id: e.target.value })}
                className="w-full rounded border border-[#2c3831] bg-[#101512] px-2.5 py-1.5 text-[#ece9e1]"
              />
            </label>
            <label className="space-y-1">
              <span className="text-[#9da89f]">Native Region</span>
              <input
                placeholder="e.g. Americas"
                value={form.native_region}
                onChange={(e) => setForm({ ...form, native_region: e.target.value })}
                className="w-full rounded border border-[#2c3831] bg-[#101512] px-2.5 py-1.5 text-[#ece9e1]"
              />
            </label>
          </div>
          <label className="block space-y-1 text-xs">
            <span className="text-[#9da89f]">Ecology Summary</span>
            <textarea
              rows={2}
              value={form.ecology_summary}
              onChange={(e) => setForm({ ...form, ecology_summary: e.target.value })}
              className="w-full rounded border border-[#2c3831] bg-[#101512] px-2.5 py-1.5 text-[#ece9e1]"
            />
          </label>
          <div className="flex items-center justify-between">
            <label className="inline-flex items-center gap-2 text-xs text-[#bcc5be]">
              <input
                type="checkbox"
                checked={form.is_target_invasive}
                onChange={(e) => setForm({ ...form, is_target_invasive: e.target.checked })}
              />
              Mark as Target Invasive Species
            </label>
            <button
              type="submit"
              disabled={submitting}
              className="rounded-md bg-[#2a6b49] px-4 py-1.5 text-xs font-medium text-white hover:bg-[#338058] disabled:opacity-50"
            >
              {submitting ? 'Saving...' : 'Save to SQLite Database'}
            </button>
          </div>
        </form>
      )}

      <div className="space-y-4">
        {items.map((sp) => (
          <article
            key={sp.id}
            className="rounded-lg border border-[#26332c] bg-[#161e1a] p-5"
          >
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <div className="flex items-center gap-2">
                  <h2 className="text-lg font-semibold text-[#ece9e1]">{sp.common_name}</h2>
                  {sp.is_target_invasive && (
                    <span className="rounded-full border border-[#614724] bg-[#2a2012] px-2 py-0.5 text-[10px] font-medium text-[#eab66e]">
                      Target Invasive
                    </span>
                  )}
                </div>
                <p className="text-sm italic text-[#b8a88a]">{sp.scientific_name}</p>
                {sp.nepali_name && (
                  <p className="text-xs text-[#9da89f] mt-0.5">Nepali name: {sp.nepali_name}</p>
                )}
              </div>

              <div className="text-right text-xs text-[#9da89f] space-y-1">
                <div>
                  Family: <strong className="text-[#ece9e1]">{sp.family}</strong>
                </div>
                <div>Taxonomic status: {sp.taxonomic_status}</div>
                <button
                  type="button"
                  onClick={() => handleOpenDossier(sp.slug)}
                  className="inline-flex items-center gap-1 rounded border border-[#34694d] bg-[#162b20] px-2.5 py-1 text-[11px] font-medium text-[#9be7b9] hover:bg-[#1e3a2b]"
                >
                  <Eye className="h-3 w-3" />
                  Open Full Profile &amp; Suitability
                </button>
              </div>
            </div>

            <div className="mt-4 grid grid-cols-1 md:grid-cols-2 gap-4 text-xs text-[#bcc5be]">
              <div className="rounded border border-[#243029] bg-[#121815] p-3 space-y-1.5">
                <p className="font-semibold text-[#d7dfd9]">Ecology &amp; Habitat Scope</p>
                <p>{sp.ecology_summary || 'Data unavailable'}</p>
                <p className="text-[#94a097]">{sp.habitat_notes || 'Pending field/GIS integration.'}</p>
              </div>
              <div className="rounded border border-[#243029] bg-[#121815] p-3 space-y-1.5">
                <p className="font-semibold text-[#d7dfd9]">External Taxonomy &amp; Observations</p>
                <p>Native range: {sp.native_region || 'Data unavailable'}</p>
                <p>
                  GBIF TaxonKey: {sp.gbif_taxon_key ?? 'Data unavailable'} &middot; iNaturalist ID:{' '}
                  {sp.inat_taxon_id ?? 'Data unavailable'}
                </p>
                <p>Elevation profile: {sp.elevation_notes || 'Data unavailable'}</p>
                <p className="text-[#d9b27a]">Observations: {sp.observation_data_status}</p>
                <p className="text-[11px] text-[#7f8c83]">Source: {sp.metadata_source}</p>
              </div>
            </div>
          </article>
        ))}
      </div>

      {(dossier || loadingDossier) && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 p-4 overflow-y-auto" role="dialog" aria-modal="true" aria-label="Species Detailed Profile">
          <div className="max-w-4xl w-full rounded-xl border border-[#34694d] bg-[#121a16] p-6 space-y-5 text-xs shadow-2xl max-h-[90vh] overflow-y-auto">
            {loadingDossier && !dossier ? (
              <div className="py-12 text-center text-[#9da89f]">Loading botanical dossier, photos, and suitability projections...</div>
            ) : (
              dossier && (
                <>
                  <div className="flex items-start justify-between gap-4">
                    <div>
                      <h2 className="text-xl font-semibold text-[#ece9e1]">{dossier.species.common_name}</h2>
                      <p className="text-sm italic text-[#b8a88a]">{dossier.species.scientific_name} ({dossier.species.family})</p>
                      {dossier.species.nepali_name && <p className="text-xs text-[#9da89f]">Nepali: {dossier.species.nepali_name}</p>}
                    </div>
                    <button
                      type="button"
                      onClick={() => setDossier(null)}
                      className="rounded p-1.5 text-[#9da89f] hover:bg-[#1f2c25]"
                      aria-label="Close species profile"
                    >
                      <X className="h-5 w-5" />
                    </button>
                  </div>

                  {dossier.photos?.length > 0 && (
                    <div>
                      <div className="text-[11px] font-semibold uppercase tracking-wider text-[#8fa195] mb-2">
                        Verified Dataset Reference Photographs
                      </div>
                      <div className="grid grid-cols-3 sm:grid-cols-6 gap-2">
                        {dossier.photos.map((url, idx) => (
                          <img
                            key={idx}
                            src={url}
                            alt={`${dossier.species.scientific_name} reference ${idx + 1}`}
                            className="h-20 w-full rounded object-cover border border-[#28352e]"
                          />
                        ))}
                      </div>
                    </div>
                  )}

                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                    <div className="rounded bg-[#0e1512] p-3 border border-[#24322a] space-y-1">
                      <div className="font-semibold text-[#ece9e1]">Ecology, Habitat &amp; Known Distribution</div>
                      <p className="text-[#cbd5ce]">{dossier.species.ecology_summary || 'Data unavailable'}</p>
                      <p className="text-[#9da89f]">{dossier.species.habitat_notes || ''}</p>
                      <p className="text-[#8fa195]">Native range: {dossier.species.native_region || 'Data unavailable'} &middot; Elevation: {dossier.species.elevation_notes || 'N/A'}</p>
                    </div>
                    <div className="rounded bg-[#0e1512] p-3 border border-[#24322a] space-y-1">
                      <div className="font-semibold text-[#ece9e1]">Nepal Observations &amp; Suitability Summary</div>
                      <p>Nepal records: <strong className="text-[#8be0ac]">{dossier.nepal_observations?.verified ?? 0} verified</strong> / <strong className="text-amber-300">{dossier.nepal_observations?.unverified ?? 0} unverified</strong> (Global dataset: {dossier.nepal_observations?.global_total ?? 0})</p>
                      {dossier.suitability_model ? (
                        <>
                          <p>Spatial Block CV AUC: <strong className="text-[#8be0ac]">{dossier.suitability_model.spatial_cv_metrics?.auc}</strong> | Max TSS: {dossier.suitability_model.spatial_cv_metrics?.max_tss} ({dossier.suitability_model.validation_quality})</p>
                          <p className="text-[#9da89f]">Top baseline districts: {(dossier.top_baseline_districts || []).slice(0, 4).map((d) => `${d.district} (${d.current_suitability_mean})`).join(', ')}</p>
                        </>
                      ) : (
                        <p className="text-[#9da89f]">Habitat suitability model not yet generated for this registered species.</p>
                      )}
                    </div>
                  </div>

                  {dossier.suitability_model?.scenario_stats && (
                    <div className="rounded bg-[#0e1512] p-3 border border-[#24322a] overflow-x-auto">
                      <div className="font-semibold text-[#ece9e1] mb-2">Future CMIP6 Scenario Comparisons</div>
                      <table className="w-full text-left text-[11px]">
                        <thead className="text-[#8fa195] border-b border-[#222f28]">
                          <tr>
                            <th className="py-1 pr-3">Scenario &amp; Horizon</th>
                            <th className="py-1 pr-3">Baseline Suitable %</th>
                            <th className="py-1 pr-3">Future Suitable %</th>
                            <th className="py-1 pr-3">Potentially Newly Suitable %</th>
                            <th className="py-1">Mean Uncertainty</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-[#1b2620]">
                          {Object.values(dossier.suitability_model.scenario_stats).map((sc) => (
                            <tr key={sc.scenario_key}>
                              <td className="py-1 pr-3 text-[#ece9e1]">{sc.ssp_label} ({sc.period})</td>
                              <td className="py-1 pr-3">{sc.pct_nepal_currently_suitable}%</td>
                              <td className="py-1 pr-3 text-[#8be0ac]">{sc.pct_nepal_future_suitable}%</td>
                              <td className="py-1 pr-3 text-amber-300">+{sc.pct_nepal_potentially_newly_suitable}%</td>
                              <td className="py-1 text-[#9da89f]">{sc.mean_uncertainty}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}

                  <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-[#24322a]">
                    <div className="text-[10px] text-[#8fa195]">
                      Sources: {(dossier.references || []).join(' | ')}
                    </div>
                    <div className="flex gap-2">
                      <Link to="/distribution-map" className="rounded border border-[#34694d] bg-[#162b20] px-3 py-1.5 text-[#9be7b9]">Nepal Map</Link>
                      <Link to="/climate-analysis" className="rounded border border-[#34694d] bg-[#1f4d36] px-3 py-1.5 text-white">Climate Analysis</Link>
                      <button type="button" onClick={() => setDossier(null)} className="rounded bg-[#26332c] px-3 py-1.5 text-[#ece9e1]">Close</button>
                    </div>
                  </div>
                </>
              )
            )}
          </div>
        </div>
      )}
    </div>
  )
}
