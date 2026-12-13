import { useState } from 'react'
import { Plus, Sprout, X } from 'lucide-react'
import { createSpecies } from '../services/api'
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

              <div className="text-right text-xs text-[#9da89f] space-y-0.5">
                <div>
                  Family: <strong className="text-[#ece9e1]">{sp.family}</strong>
                </div>
                <div>Taxonomic status: {sp.taxonomic_status}</div>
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
    </div>
  )
}
