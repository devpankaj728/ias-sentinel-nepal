import { Info, ShieldCheck } from 'lucide-react'

export default function AboutProject({ overview }) {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-[#ece9e1] flex items-center gap-2">
          <Info className="h-6 w-6 text-[#62b580]" />
          About IAS Sentinel Nepal
        </h1>
        <p className="text-sm text-[#9da89f] mt-1">
          Architecture, research objectives, and non-negotiable scientific standards.
        </p>
      </div>

      <section className="rounded-lg border border-[#26332c] bg-[#161e1a] p-5 space-y-3 text-sm text-[#c7cfc9]">
        <h2 className="text-base font-semibold text-[#ece9e1]">Project Mission</h2>
        <p className="leading-relaxed">
          IAS Sentinel Nepal is an AI-powered environmental monitoring platform investigating how
          climate change may influence the potential distribution and spread of invasive alien plant
          species in Nepal. It integrates plant identification, biodiversity records, climate
          datasets, GIS layers, habitat suitability modelling, citizen science, and early-warning
          decision support inside a unified architecture.
        </p>
        <p className="rounded border-l-2 border-[#4c9a68] bg-[#121815] px-4 py-2.5 text-[#e6e4dc]">
          <strong>Central Research Question:</strong>{' '}
          {overview?.research_question ||
            'How could changing climate conditions influence the potential distribution of invasive alien plants in Nepal, and which locations should be monitored?'}
        </p>
      </section>

      <section className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="rounded-lg border border-[#26332c] bg-[#161e1a] p-5 space-y-2 text-xs text-[#bcc5be]">
          <h2 className="text-sm font-semibold text-[#ece9e1]">
            Two-Level AI Identification Architecture (Phase 2)
          </h2>
          <p>
            <strong className="text-[#9be7b9]">Tier 1 — General Plant Identification:</strong>{' '}
            Outputs common name, scientific name, family, confidence where supported, and
            alternative matches, strictly bounded by the pretrained model&apos;s supported taxa.
          </p>
          <p>
            <strong className="text-[#eab66e]">Tier 2 — Invasive Species Screening:</strong>{' '}
            Screens specifically for target invasive flora (<em>Ageratina adenophora</em>,{' '}
            <em>Mikania micrantha</em>, <em>Lantana camara</em>, and future additions) with five
            honest outcomes: Possible invasive match, High-confidence model match, Uncertain
            identification, No target species detected, or Unknown/unsupported plant.
          </p>
          <p className="text-[#d9b27a]">
            Safeguard: An unknown result is never interpreted as proof that a plant is non-invasive.
          </p>
        </div>

        <div className="rounded-lg border border-[#26332c] bg-[#161e1a] p-5 space-y-2 text-xs text-[#bcc5be]">
          <h2 className="text-sm font-semibold text-[#ece9e1]">
            Climate-Change Suitability Framework (Phases 4–5)
          </h2>
          <p>
            Investigates average temperature, min/max temperature, temperature seasonality, annual
            and seasonal precipitation, elevation, and land cover across historical baselines and
            accessible CMIP6 / SSP scenarios.
          </p>
          <p>
            Separates suitability classes into: currently suitable, persistently suitable, newly
            suitable, declining suitability, and areas requiring further investigation.
          </p>
          <p className="text-[#d9b27a]">
            Safeguard: Environmental suitability never equals confirmed species occurrence or
            invasion probability.
          </p>
        </div>
      </section>

      <section className="rounded-lg border border-[#26332c] bg-[#161e1a] p-5 space-y-3">
        <div className="flex items-center gap-2">
          <ShieldCheck className="h-5 w-5 text-[#62b580]" />
          <h2 className="text-base font-semibold text-[#ece9e1]">
            Scientific Integrity Standards
          </h2>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5 text-xs text-[#bcc5be]">
          {(overview?.integrity_principles || []).map((rule) => (
            <div
              key={rule.code}
              className="rounded border border-[#243029] bg-[#121815] p-3"
            >
              <span className="font-mono text-[10px] text-[#77b68d] block mb-1">
                {rule.code}
              </span>
              {rule.statement}
            </div>
          ))}
        </div>
      </section>
    </div>
  )
}
