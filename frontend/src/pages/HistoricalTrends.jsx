import { useEffect, useState } from 'react'
import { Activity } from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import IntegrityBanner from '../components/IntegrityBanner'
import { fetchEnvironmentalTrends } from '../services/api'

export default function HistoricalTrends() {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    fetchEnvironmentalTrends()
      .then(setData)
      .finally(() => setLoading(false))
  }, [])

  const np = data?.nasa_power
  const composite = np?.annual_composite || []
  const stations = np?.stations || []
  const obsSeries = data?.observation_effort_series || []
  const speciesByDistrict = data?.species_by_district || []
  const suitabilityShifts = data?.suitability_shift_series || []

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-[#ece9e1] flex items-center gap-2">
          <Activity className="h-6 w-6 text-[#62b580]" />
          Historical Climate &amp; Observation Trends (1990–2024)
        </h1>
        <p className="text-sm text-[#9da89f] mt-1">
          Multi-decadal NASA POWER MERRA-2 temperature/precipitation trajectories across 7 Nepal stations alongside reporting-effort-aware occurrence trends.
        </p>
      </div>

      <IntegrityBanner
        title="Reporting Effort Caveat"
        message={
          data?.reporting_bias_disclaimer ||
          'Rising annual observation counts heavily reflect smartphone & iNaturalist citizen-science adoption rather than true invasive expansion rate.'
        }
      />

      {loading && <div className="text-xs text-[#9da89f]">Loading 1990–2024 historical trends...</div>}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="rounded-lg border border-[#26332c] bg-[#161e1a] p-4">
          <h3 className="text-sm font-semibold text-[#ece9e1] mb-1">
            Nepal 7-Station Composite Annual Temperature (°C)
          </h3>
          <p className="text-[11px] text-[#8fa195] mb-3">NASA POWER T2M (1990–2024).</p>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={composite}>
                <CartesianGrid strokeDasharray="3 3" stroke="#24322a" />
                <XAxis dataKey="year" stroke="#9da89f" fontSize={11} />
                <YAxis stroke="#9da89f" fontSize={11} domain={['auto', 'auto']} unit="°C" />
                <Tooltip contentStyle={{ backgroundColor: '#121815', border: '1px solid #2d3d33', fontSize: 12 }} />
                <Line type="monotone" dataKey="mean_temp_c" name="Mean Temp (°C)" stroke="#e07a5f" strokeWidth={2} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-lg border border-[#26332c] bg-[#161e1a] p-4">
          <h3 className="text-sm font-semibold text-[#ece9e1] mb-1">
            Annual Nepal Occurrence Records (Observer Effort Context)
          </h3>
          <p className="text-[11px] text-[#8fa195] mb-3">Verified GBIF/iNaturalist vs Unverified Citizen Reports.</p>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={obsSeries}>
                <CartesianGrid strokeDasharray="3 3" stroke="#24322a" />
                <XAxis dataKey="year" stroke="#9da89f" fontSize={10} />
                <YAxis stroke="#9da89f" fontSize={11} />
                <Tooltip contentStyle={{ backgroundColor: '#121815', border: '1px solid #2d3d33', fontSize: 12 }} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="verified_records" stackId="a" name="Verified Records" fill="#22c55e" />
                <Bar dataKey="citizen_records" stackId="a" name="Unverified Citizen Reports" fill="#f59e0b" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-lg border border-[#26332c] bg-[#161e1a] p-4">
          <h3 className="text-sm font-semibold text-[#ece9e1] mb-1">
            Species Records by Top Represented Districts
          </h3>
          <p className="text-[11px] text-[#8fa195] mb-3">Reflects digitization intensity &amp; road-corridor effort alongside presence.</p>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={speciesByDistrict}>
                <CartesianGrid strokeDasharray="3 3" stroke="#24322a" />
                <XAxis dataKey="district" stroke="#9da89f" fontSize={10} angle={-20} textAnchor="end" height={50} />
                <YAxis stroke="#9da89f" fontSize={11} />
                <Tooltip contentStyle={{ backgroundColor: '#121815', border: '1px solid #2d3d33', fontSize: 12 }} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="ageratina" stackId="sp" name="Banmara" fill="#22c55e" />
                <Bar dataKey="mikania" stackId="sp" name="Mikania" fill="#f59e0b" />
                <Bar dataKey="lantana" stackId="sp" name="Lantana" fill="#38bdf8" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-lg border border-[#26332c] bg-[#161e1a] p-4">
          <h3 className="text-sm font-semibold text-[#ece9e1] mb-1">
            Projected Suitability Trajectory (% Nepal Land Area, CMIP6 SSP3-7.0)
          </h3>
          <p className="text-[11px] text-[#8fa195] mb-3">Baseline (1981–2010) vs CMIP6 horizons across the 3 target species.</p>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={suitabilityShifts}>
                <CartesianGrid strokeDasharray="3 3" stroke="#24322a" />
                <XAxis dataKey="horizon" stroke="#9da89f" fontSize={11} />
                <YAxis stroke="#9da89f" fontSize={11} unit="%" />
                <Tooltip contentStyle={{ backgroundColor: '#121815', border: '1px solid #2d3d33', fontSize: 12 }} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Line type="monotone" dataKey="ageratina_ssp370" name="Banmara (SSP3-7.0)" stroke="#22c55e" strokeWidth={2} />
                <Line type="monotone" dataKey="mikania_ssp370" name="Mikania (SSP3-7.0)" stroke="#f59e0b" strokeWidth={2} />
                <Line type="monotone" dataKey="lantana_ssp370" name="Lantana (SSP3-7.0)" stroke="#38bdf8" strokeWidth={2} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <div className="rounded-lg border border-[#26332c] bg-[#161e1a] overflow-x-auto">
        <div className="px-4 py-3 border-b border-[#24322a] text-sm font-semibold text-[#ece9e1]">
          NASA POWER Sentinel Station Climate Slopes ({np?.spatial_resolution_note})
        </div>
        <table className="w-full text-left text-xs">
          <thead className="bg-[#121815] text-[10px] uppercase text-[#9da89f]">
            <tr>
              <th className="px-4 py-2">Station</th>
              <th className="px-4 py-2">Zone / Province</th>
              <th className="px-4 py-2">1990–2009 Temp</th>
              <th className="px-4 py-2">2015–2024 Temp</th>
              <th className="px-4 py-2">Warming Slope (/decade)</th>
              <th className="px-4 py-2">Mean Annual Precip</th>
              <th className="px-4 py-2">Precip Trend (/decade)</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#202a24]">
            {stations.map((st) => (
              <tr key={st.station_id} className="hover:bg-[#1a241f]">
                <td className="px-4 py-2 font-medium text-[#ece9e1]">{st.station_name}</td>
                <td className="px-4 py-2 text-[#9da89f]">{st.zone} ({st.province})</td>
                <td className="px-4 py-2 text-[#cbd5ce]">{st.baseline_mean_temp_c}°C</td>
                <td className="px-4 py-2 text-[#ece9e1]">{st.recent_mean_temp_c}°C</td>
                <td className={`px-4 py-2 font-medium ${st.temp_trend_degc_per_decade > 0 ? 'text-amber-300' : 'text-sky-300'}`}>
                  {st.temp_trend_degc_per_decade >= 0 ? '+' : ''}{st.temp_trend_degc_per_decade} °C (p={st.temp_trend_p_value})
                </td>
                <td className="px-4 py-2 text-[#cbd5ce]">{st.mean_annual_precip_mm} mm</td>
                <td className="px-4 py-2 text-[#9da89f]">
                  {st.precip_trend_mm_per_decade >= 0 ? '+' : ''}{st.precip_trend_mm_per_decade} mm (p={st.precip_trend_p_value})
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
