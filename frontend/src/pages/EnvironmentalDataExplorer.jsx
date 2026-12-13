import { useState } from 'react'
import { Database, ExternalLink } from 'lucide-react'

export default function EnvironmentalDataExplorer({ dataSources }) {
  const [categoryFilter, setCategoryFilter] = useState('All')
  const items = dataSources?.items || []
  const categories = ['All', ...new Set(items.map((item) => item.category))]
  const filtered =
    categoryFilter === 'All'
      ? items
      : items.filter((item) => item.category === categoryFilter)

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-[#ece9e1] flex items-center gap-2">
            <Database className="h-6 w-6 text-[#62b580]" />
            Environmental Data Explorer
          </h1>
          <p className="text-sm text-[#9da89f] mt-1">
            Verified licensing, coverage, and suitability assessment for biodiversity, climate, image, and geospatial datasets.
          </p>
        </div>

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
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {filtered.map((src) => (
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
              <span className="rounded bg-[#1b2720] px-2 py-0.5 text-[#d9b27a]">
                {src.integration_status}
              </span>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
