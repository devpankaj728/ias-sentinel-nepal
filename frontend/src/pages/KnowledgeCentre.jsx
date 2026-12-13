import { useEffect, useState } from 'react'
import { BookOpen, FileText, Search, Send } from 'lucide-react'
import IntegrityBanner from '../components/IntegrityBanner'
import { askKnowledge, fetchKnowledgeDocuments, searchKnowledge } from '../services/api'

const SUGGESTED_QUESTIONS = [
  'What Spatial Block CV AUC did the habitat suitability models achieve?',
  'What environmental datasets and CMIP6 scenarios are used in Phase 5?',
  'Why can satellite NDVI not confirm invasive plant species presence?',
  'How are unverified citizen reports separated from verified records?',
]

export default function KnowledgeCentre() {
  const [docs, setDocs] = useState([])
  const [searchQuery, setSearchQuery] = useState('')
  const [searchRes, setSearchRes] = useState(null)
  const [question, setQuestion] = useState('')
  const [qaResult, setQaResult] = useState(null)
  const [asking, setAsking] = useState(false)

  useEffect(() => {
    fetchKnowledgeDocuments()
      .then((res) => setDocs(res?.documents || []))
      .catch(() => {})
  }, [])

  async function handleSearch(e) {
    e.preventDefault()
    if (searchQuery.trim().length < 2) return
    const res = await searchKnowledge(searchQuery.trim())
    setSearchRes(res)
  }

  async function handleAsk(customQ = null) {
    const q = (customQ || question).trim()
    if (q.length < 3) return
    if (customQ) setQuestion(customQ)
    setAsking(true)
    try {
      const res = await askKnowledge(q)
      setQaResult(res)
    } finally {
      setAsking(false)
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-[#ece9e1] flex items-center gap-2">
          <BookOpen className="h-6 w-6 text-[#62b580]" />
          Research &amp; Knowledge Centre
        </h1>
        <p className="text-sm text-[#9da89f] mt-1">
          Indexed technical documentation, methodology references, dataset licenses, and a document-grounded Q&amp;A assistant with explicit source citations.
        </p>
      </div>

      <IntegrityBanner
        title="Zero-Hallucination Citation Safeguard"
        message="All knowledge searches and assistant answers synthesize ONLY indexed local project documentation files (docs/, README.md, data/reports/, data/metadata/) and cite exact document filenames and sections."
      />

      {/* Document-Grounded Assistant */}
      <div className="rounded-lg border border-[#2c4536] bg-[#161e1a] p-5 space-y-4">
        <h2 className="text-sm font-semibold text-[#ece9e1]">
          Document-Grounded Research Assistant
        </h2>
        <div className="flex flex-wrap gap-2">
          {SUGGESTED_QUESTIONS.map((sq) => (
            <button
              key={sq}
              type="button"
              onClick={() => handleAsk(sq)}
              className="rounded-full border border-[#2d4537] bg-[#121c17] px-3 py-1 text-[11px] text-[#9be7b9] hover:bg-[#1b2c23]"
            >
              {sq}
            </button>
          ))}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault()
            handleAsk()
          }}
          className="flex flex-wrap gap-2"
        >
          <input
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Ask a question grounded in project methodology, model evaluation, data sources, or limitations..."
            className="flex-1 min-w-[240px] rounded border border-[#2d3d33] bg-[#0e1512] px-3 py-2 text-xs text-[#ece9e1]"
            aria-label="Ask research question"
          />
          <button
            type="submit"
            disabled={asking || question.trim().length < 3}
            className="inline-flex items-center gap-1.5 rounded bg-[#1f4d36] border border-[#34694d] px-4 py-2 text-xs font-semibold text-[#eef2ec] hover:bg-[#275e42] disabled:opacity-50"
          >
            <Send className="h-3.5 w-3.5" />
            {asking ? 'Searching Docs...' : 'Ask Grounded Assistant'}
          </button>
        </form>

        {qaResult && (
          <div className="rounded border border-[#2b3c32] bg-[#111714] p-4 space-y-3 text-xs">
            <div className="whitespace-pre-line text-[#ece9e1] leading-relaxed">{qaResult.answer}</div>
            {qaResult.citations?.length > 0 && (
              <div className="pt-2 border-t border-[#222f28] space-y-1">
                <div className="text-[11px] font-semibold text-[#8be0ac]">Verified Local Sources Cited:</div>
                {qaResult.citations.map((c, idx) => (
                  <div key={idx} className="text-[11px] text-[#9da89f]">
                    • <code className="text-[#cbd5ce]">{c.source_file}</code> — {c.section_title} (relevance {c.relevance_score})
                  </div>
                ))}
              </div>
            )}
            <div className="text-[10px] text-amber-300/90">{qaResult.disclaimer}</div>
          </div>
        )}
      </div>

      {/* Document Search */}
      <div className="rounded-lg border border-[#26332c] bg-[#161e1a] p-5 space-y-4">
        <h2 className="text-sm font-semibold text-[#ece9e1]">Search Project Knowledge Base</h2>
        <form onSubmit={handleSearch} className="flex flex-wrap gap-2">
          <input
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search terms (e.g. CHELSA, SSP3-7.0, verification, PlantCLEF, Spatial Block CV)..."
            className="flex-1 min-w-[240px] rounded border border-[#2d3d33] bg-[#0e1512] px-3 py-2 text-xs text-[#ece9e1]"
            aria-label="Search knowledge base"
          />
          <button
            type="submit"
            className="inline-flex items-center gap-1.5 rounded bg-[#162b20] border border-[#34694d] px-4 py-2 text-xs font-medium text-[#9be7b9] hover:bg-[#1d392a]"
          >
            <Search className="h-3.5 w-3.5" />
            Search Docs
          </button>
        </form>

        {searchRes && (
          <div className="space-y-2">
            <div className="text-xs text-[#9da89f]">
              {searchRes.total_hits} section match(es) for &ldquo;{searchRes.query}&rdquo;
            </div>
            {(searchRes.results || []).map((hit, idx) => (
              <div key={idx} className="rounded border border-[#24322a] bg-[#121815] p-3 text-xs space-y-1">
                <div className="flex flex-wrap justify-between gap-2">
                  <span className="font-semibold text-[#8be0ac]">{hit.section_title}</span>
                  <span className="font-mono text-[11px] text-[#9da89f]">{hit.source_file}</span>
                </div>
                <p className="text-[#cbd5ce] whitespace-pre-line">{hit.excerpt}</p>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Indexed Project Documentation Table */}
      <div className="rounded-lg border border-[#26332c] bg-[#161e1a] overflow-x-auto">
        <div className="px-4 py-3 border-b border-[#24322a] text-sm font-semibold text-[#ece9e1] flex items-center gap-2">
          <FileText className="h-4 w-4 text-[#62b580]" />
          Indexed Documentation &amp; Metadata Repository ({docs.length} documents)
        </div>
        <table className="w-full text-left text-xs">
          <thead className="bg-[#121815] text-[10px] uppercase text-[#9da89f]">
            <tr>
              <th className="px-4 py-2">Document</th>
              <th className="px-4 py-2">Path</th>
              <th className="px-4 py-2">Sections</th>
              <th className="px-4 py-2">Summary Excerpt</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#202a24]">
            {docs.map((doc) => (
              <tr key={doc.path} className="hover:bg-[#1a241f]">
                <td className="px-4 py-2 font-medium text-[#ece9e1]">{doc.title}</td>
                <td className="px-4 py-2 font-mono text-[11px] text-[#8be0ac]">{doc.path}</td>
                <td className="px-4 py-2 text-[#cbd5ce]">{doc.section_count}</td>
                <td className="px-4 py-2 text-[#9da89f] max-w-md truncate">{doc.preview}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
