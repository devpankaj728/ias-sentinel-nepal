import { useState } from 'react'
import { NavLink } from 'react-router-dom'
import {
  Activity,
  AlertTriangle,
  BookOpen,
  Compass,
  Database,
  FileDown,
  Flame,
  Info,
  Layers,
  LayoutDashboard,
  Leaf,
  Map as MapIcon,
  Menu,
  Microscope,
  Mountain,
  Satellite,
  ShieldAlert,
  Sprout,
  TrendingUp,
  Users,
  X,
} from 'lucide-react'
import { MODULE_GROUPS, MODULE_ROUTES } from '../data/modules'

const ICONS = {
  overview: LayoutDashboard,
  'plant-identification': Microscope,
  'species-explorer': Sprout,
  'climate-analysis': Flame,
  'current-suitability': Layers,
  'future-scenarios': TrendingUp,
  'newly-suitable-areas': Compass,
  'distribution-map': MapIcon,
  'protected-areas': Mountain,
  'citizen-reporting': Users,
  'early-warning': AlertTriangle,
  'priority-ranking': ShieldAlert,
  'environmental-data': Database,
  'historical-trends': Activity,
  'satellite-monitoring': Satellite,
  'spread-pathways': Leaf,
  'knowledge-centre': BookOpen,
  'reports-downloads': FileDown,
  about: Info,
}

export default function Layout({ children, health, overview }) {
  const [mobileOpen, setMobileOpen] = useState(false)

  const moduleStatusMap = new Map(
    (overview?.modules || []).map((mod) => [mod.slug, mod])
  )

  const navContent = (
    <div className="flex h-full flex-col bg-[#0e1512] border-r border-[#24322a]">
      <div className="flex items-center justify-between px-4 py-4 border-b border-[#24322a]">
        <div>
          <div className="flex items-center gap-2">
            <span className="inline-flex h-7 w-7 items-center justify-center rounded-md bg-[#1f4d36] text-[#8be0ac] border border-[#326e4e]">
              <Leaf className="h-4 w-4" />
            </span>
            <span className="text-sm font-semibold tracking-wide text-[#ece9e1]">
              IAS SENTINEL NEPAL
            </span>
          </div>
          <p className="mt-1 text-[11px] text-[#8fa195]">
            Climate &amp; Invasive Flora Observatory
          </p>
        </div>
        <button
          type="button"
          onClick={() => setMobileOpen(false)}
          className="lg:hidden rounded p-1 text-[#9da89f] hover:bg-[#1a2620]"
          aria-label="Close navigation"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      <div className="flex-1 overflow-y-auto px-3 py-4 space-y-5">
        {MODULE_GROUPS.map((group) => {
          const items = MODULE_ROUTES.filter((m) => m.group === group)
          return (
            <div key={group}>
              <h3 className="px-2 mb-1.5 text-[10px] font-semibold uppercase tracking-wider text-[#738579]">
                {group}
              </h3>
              <ul className="space-y-0.5">
                {items.map((item) => {
                  const Icon = ICONS[item.slug] || Leaf
                  const modInfo = moduleStatusMap.get(item.slug)
                  const isActiveModule = modInfo?.status === 'active'
                  return (
                    <li key={item.slug}>
                      <NavLink
                        to={item.path}
                        end={item.path === '/'}
                        onClick={() => setMobileOpen(false)}
                        className={({ isActive }) =>
                          `flex items-center justify-between gap-2 rounded-md px-2.5 py-1.5 text-xs transition-colors ${
                            isActive
                              ? 'bg-[#1b3a2b] text-[#eef2ec] border border-[#34694d]'
                              : 'text-[#b6bfb8] hover:bg-[#16211c] hover:text-[#ece9e1] border border-transparent'
                          }`
                        }
                      >
                        <span className="flex items-center gap-2 truncate">
                          <Icon className="h-3.5 w-3.5 shrink-0 text-[#6ab284]" />
                          <span className="truncate">{item.name}</span>
                        </span>
                        <span
                          className={`shrink-0 rounded px-1.5 py-0.5 text-[9px] font-medium uppercase ${
                            !overview
                              ? 'bg-[#1b221e] text-[#738579]'
                              : isActiveModule
                              ? 'bg-[#1f4d36] text-[#9be7b9]'
                              : 'bg-[#1b221e] text-[#848f87]'
                          }`}
                        >
                          {!overview ? '...' : isActiveModule ? 'Live' : modInfo?.phase_target || 'Soon'}
                        </span>
                      </NavLink>
                    </li>
                  )
                })}
              </ul>
            </div>
          )
        })}
      </div>

      <div className="border-t border-[#24322a] p-3 text-[11px] text-[#8fa195] bg-[#0b110e]">
        <div className="flex items-center justify-between">
          <span>API / SQLite</span>
          <span
            className={`inline-flex items-center gap-1.5 font-medium ${
              !health ? 'text-[#9da89f]' : health?.database_connected ? 'text-[#7fd39e]' : 'text-[#e07a5f]'
            }`}
          >
            <span
              className={`h-2 w-2 rounded-full ${
                !health ? 'bg-[#64748b]' : health?.database_connected ? 'bg-[#4fb477]' : 'bg-[#d65a47]'
              }`}
            />
            {!health ? 'Checking...' : health?.database_connected ? 'Connected' : 'Offline'}
          </span>
        </div>
        <div className="mt-1 flex items-center justify-between text-[#738579]">
          <span>Build Stage</span>
          <span>{health ? `Phase ${health.current_phase}` : '...'}</span>
        </div>
      </div>
    </div>
  )

  return (
    <div className="min-h-screen flex bg-[#111614] text-[#ece9e1]">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:block lg:w-72 lg:shrink-0 lg:sticky lg:top-0 lg:h-screen">
        {navContent}
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-black/70"
            onClick={() => setMobileOpen(false)}
          />
          <aside className="relative z-10 w-72 max-w-[85vw] h-full">
            {navContent}
          </aside>
        </div>
      )}

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="sticky top-0 z-30 border-b border-[#24322a] bg-[#121916]/95 backdrop-blur px-4 sm:px-6 py-3">
          <div className="flex items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={() => setMobileOpen(true)}
                className="lg:hidden rounded-md border border-[#2c3831] bg-[#18201c] p-2 text-[#c8cfc9]"
                aria-label="Open navigation"
              >
                <Menu className="h-4 w-4" />
              </button>
              <div>
                <p className="text-xs uppercase tracking-widest text-[#77b68d] font-semibold">
                  Nepal Invasive Alien Plant Observatory
                </p>
                <p className="text-xs text-[#9da89f] hidden sm:block">
                  Scientific Integrity Mode: Zero fabricated data &middot; Explicit uncertainty reporting
                </p>
              </div>
            </div>
            <div className="flex items-center gap-2 text-xs">
              <span className="rounded-full border border-[#345944] bg-[#162b20] px-3 py-1 text-[#a5e6be] font-medium">
                {health ? `Phase ${health.current_phase} Active` : 'Connecting...'}
              </span>
            </div>
          </div>
        </header>

        <main className="flex-1 px-4 sm:px-6 lg:px-8 py-6 max-w-7xl w-full mx-auto">
          {children}
        </main>
      </div>
    </div>
  )
}
