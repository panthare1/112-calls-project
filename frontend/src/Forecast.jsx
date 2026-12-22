import { useState, useEffect } from 'react'
import { apiGet } from './api'

// Chart size in SVG units. The SVG scales to the page width via viewBox.
const WIDTH = 640
const HEIGHT = 260
const PAD = { top: 16, right: 16, bottom: 32, left: 56 }
const COLOR = '#4a90e2'          // same blue as the rest of the app (one series, so one color)
const TEXT = '#718096'           // axis text stays grey, not the series color
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

const METHOD_LABELS = {
  seasonal_naive: 'same month last year',
  seasonal_profile: '12-month level × seasonal factor',
}

// Months as one number, so a missing month leaves a real gap on the x-axis.
const monthIndex = (p) => p.year * 12 + (p.month - 1)
const monthLabel = (p) => `${MONTHS[p.month - 1]} ${String(p.year).slice(2)}`

// "Nice" y-axis ticks (e.g. 0, 20k, 40k...) instead of odd numbers like 17,384.
function niceTicks(max, count = 4) {
  if (max <= 0) return [0]
  const rough = max / count
  const power = 10 ** Math.floor(Math.log10(rough))
  const step = [1, 2, 5, 10].map(m => m * power).find(s => s >= rough)
  const ticks = []
  for (let v = 0; v <= max + step * 0.001; v += step) ticks.push(v)
  if (ticks[ticks.length - 1] < max) ticks.push(ticks[ticks.length - 1] + step)
  return ticks
}

const short = (n) => (n >= 10000 ? `${Math.round(n / 1000)}k` : n.toLocaleString())

function ForecastChart({ history, forecast }) {
  const all = [...history, ...forecast]
  const first = monthIndex(all[0])
  const last = monthIndex(all[all.length - 1])
  const maxValue = Math.max(...history.map(p => p.incidents), ...forecast.map(p => p.high))
  const ticks = niceTicks(maxValue)
  const yMax = ticks[ticks.length - 1]

  // Turn data values into SVG coordinates.
  const x = (p) => PAD.left + ((monthIndex(p) - first) / Math.max(1, last - first)) * (WIDTH - PAD.left - PAD.right)
  const y = (v) => HEIGHT - PAD.bottom - (v / yMax) * (HEIGHT - PAD.top - PAD.bottom)

  // History line: start a new piece ("M") after a missing month, so we never
  // draw a line through months we have no data for.
  const historyPath = history.map((p, i) => {
    const gap = i === 0 || monthIndex(p) - monthIndex(history[i - 1]) > 1
    return `${gap ? 'M' : 'L'}${x(p)},${y(p.incidents)}`
  }).join(' ')

  // Forecast line and band start at the last real month, so they join the history.
  const lastReal = history[history.length - 1]
  const start = { ...lastReal, expected: lastReal.incidents, low: lastReal.incidents, high: lastReal.incidents }
  const fc = [start, ...forecast]
  const forecastPath = fc.map((p, i) => `${i === 0 ? 'M' : 'L'}${x(p)},${y(p.expected)}`).join(' ')
  const bandPath = [
    ...fc.map((p, i) => `${i === 0 ? 'M' : 'L'}${x(p)},${y(p.high)}`),
    ...[...fc].reverse().map(p => `L${x(p)},${y(p.low)}`),
    'Z',
  ].join(' ')

  // Label every 3rd month so the labels don't overlap.
  const xLabels = []
  for (let i = first; i <= last; i += 3) {
    xLabels.push({ year: Math.floor(i / 12), month: (i % 12) + 1 })
  }

  return (
    <svg viewBox={`0 0 ${WIDTH} ${HEIGHT}`} width="100%" style={{ maxWidth: WIDTH, display: 'block' }}
      role="img" aria-label="Monthly unique incidents: history and forecast">
      {/* y-axis grid lines and tick labels */}
      {ticks.map(t => (
        <g key={t}>
          <line x1={PAD.left} x2={WIDTH - PAD.right} y1={y(t)} y2={y(t)} stroke="#e5e5e5" />
          <text x={PAD.left - 6} y={y(t)} textAnchor="end" dominantBaseline="middle" fontSize="11" fill={TEXT}>
            {short(t)}
          </text>
        </g>
      ))}
      {/* x-axis month labels */}
      {xLabels.map(p => (
        <text key={monthIndex(p)} x={x(p)} y={HEIGHT - PAD.bottom + 18} textAnchor="middle" fontSize="11" fill={TEXT}>
          {monthLabel(p)}
        </text>
      ))}

      <path d={bandPath} fill={COLOR} opacity="0.15" />
      <path d={historyPath} fill="none" stroke={COLOR} strokeWidth="2" />
      <path d={forecastPath} fill="none" stroke={COLOR} strokeWidth="2" strokeDasharray="6 4" />

      {/* Dots with a hover tooltip (<title>) showing the exact number */}
      {history.map(p => (
        <circle key={`h${monthIndex(p)}`} cx={x(p)} cy={y(p.incidents)} r="4" fill={COLOR} stroke="#fff" strokeWidth="2">
          <title>{`${monthLabel(p)}: ${p.incidents.toLocaleString()} incidents`}</title>
        </circle>
      ))}
      {forecast.map(p => (
        <circle key={`f${monthIndex(p)}`} cx={x(p)} cy={y(p.expected)} r="4" fill="#fff" stroke={COLOR} strokeWidth="2">
          <title>{`${monthLabel(p)} (forecast): ${p.expected.toLocaleString()} (${p.low.toLocaleString()}–${p.high.toLocaleString()})`}</title>
        </circle>
      ))}
    </svg>
  )
}

export function Forecast({ eventType, bounds }) {
  // Plain values (not the bounds object) so the effect only re-runs when they really change.
  const type = eventType || 'ALL'
  const minLat = bounds?.min_lat
  const maxLat = bounds?.max_lat
  const minLon = bounds?.min_lon
  const maxLon = bounds?.max_lon
  const requestKey = [type, minLat, maxLat, minLon, maxLon].join('|')

  // We remember which request the stored answer belongs to. If it is not the
  // current one, we are still loading - so no setState is needed when starting.
  const [result, setResult] = useState({ key: null, data: null, error: null })

  useEffect(() => {
    const params = { event_type: type }
    if (minLat != null) {
      Object.assign(params, { min_lat: minLat, max_lat: maxLat, min_lon: minLon, max_lon: maxLon })
    }
    let ignore = false   // drop answers that arrive after the user changed the filters
    apiGet('/forecast', params)
      .then(data => { if (!ignore) setResult({ key: requestKey, data, error: null }) })
      .catch(err => { if (!ignore) setResult({ key: requestKey, data: null, error: err.message }) })
    return () => { ignore = true }
  }, [type, minLat, maxLat, minLon, maxLon, requestKey])

  if (result.key !== requestKey) return <div>Loading forecast...</div>
  if (result.error) {
    // 503 = the server is running but has not built its forecast data yet
    const hint = result.error.includes('503') ? ' (the backend has not built its forecast data yet)' : ''
    return <div style={{ color: '#c53030' }}>Error loading forecast: {result.error}{hint}</div>
  }

  const { data } = result
  if (!data.history.length || !data.forecast.length) return <div>No forecast data for this selection.</div>

  const next = data.forecast[0]
  const plusMinus = Math.round((next.high - next.low) / 2)
  const where = data.scope === 'area' ? 'this map area' : 'Lithuania'

  return (
    <div>
      {/* Heading styles copied from the Analytics page so the pages look alike */}
      <h2 style={{ marginTop: 0, marginBottom: '8px', color: '#1a202c' }}>
        Forecast: {data.event_type === 'ALL' ? 'all types' : data.event_type} in {where}
      </h2>
      <p style={{ marginTop: 0, marginBottom: '20px', color: '#4a5568', fontSize: '14px' }}>
        Expected next month ({monthLabel(next)}): <strong>{next.expected.toLocaleString()}</strong> unique
        incidents (± {plusMinus.toLocaleString()}), method: {METHOD_LABELS[data.method] ?? data.method},
        backtest error: {data.backtest_mape}%
      </p>
      <ForecastChart history={data.history} forecast={data.forecast} />
      <p style={{ marginTop: '12px', fontSize: '12px', color: TEXT }}>
        Solid line = actual, dashed = forecast, shaded = likely range. Monthly data only, about 2 years
        of history; missing or partial months are left out (gaps in the line).
        {data.scope === 'area' && ` Area forecast assumes the area keeps its usual share (${(data.share * 100).toFixed(1)}%) of national incidents.`}
      </p>
    </div>
  )
}
