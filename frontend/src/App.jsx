import { useState, useEffect } from 'react'
import { BrowserRouter, Routes, Route, Link } from 'react-router-dom'
import { APIProvider, Map, AdvancedMarker, useMap } from '@vis.gl/react-google-maps'
import {
  LineChart, Line, BarChart, Bar, PieChart, Pie, Cell,
  XAxis, YAxis, Tooltip, Legend, ResponsiveContainer
} from 'recharts'
import { apiGet } from './api'
import { Forecast } from './Forecast'

const CITIES = [
  { name: 'Vilnius',    lat: 54.687, lon: 25.279 },
  { name: 'Kaunas',     lat: 54.898, lon: 23.903 },
  { name: 'Klaipėda',   lat: 55.708, lon: 21.131 },
  { name: 'Šiauliai',   lat: 55.934, lon: 23.314 },
  { name: 'Panevėžys',  lat: 55.733, lon: 24.357 },
  { name: 'Alytus',     lat: 54.396, lon: 24.045 },
  { name: 'Marijampolė', lat: 54.555, lon: 23.354 },
]

function Compare() {
  const [cityA, setCityA] = useState('Vilnius')
  const [cityB, setCityB] = useState('Kaunas')
  const [statsA, setStatsA] = useState(null)
  const [statsB, setStatsB] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    // apiGet builds the URL (and encodes the city name) for us
    Promise.all([
      apiGet('/region-stats', { city: cityA }),
      apiGet('/region-stats', { city: cityB }),
    ])
      .then(([a, b]) => {
        setStatsA(a)
        setStatsB(b)
        setError(null)   // a good answer clears any earlier error
      })
      .catch(err => setError(err.message))
  }, [cityA, cityB])

  if (error) return <div>Error: {error}</div>
  if (!statsA || !statsB) return <div>Loading...</div>

  // Merge time series for the line chart
  const allPeriods = new Set([
    ...statsA.monthly.map(r => r.period),
    ...statsB.monthly.map(r => r.period),
  ])
  const mergedMonthly = Array.from(allPeriods).sort().map(period => ({
    period,
    [cityA]: statsA.monthly.find(r => r.period === period)?.count ?? null,
    [cityB]: statsB.monthly.find(r => r.period === period)?.count ?? null,
  }))

  return (
    <div>
      <h2 style={{ marginTop: 0, marginBottom: '8px', color: '#1a202c' }}>Compare regions</h2>
      <p style={{ marginTop: 0, marginBottom: '24px', color: '#718096', fontSize: '14px' }}>
        Pick two Lithuanian cities and compare their emergency event profiles. Each city is defined as a 10 km radius around its center.
      </p>

      {/* City pickers */}
      <div style={{ display: 'flex', gap: '24px', marginBottom: '32px' }}>
        <label>
          City A:{' '}
          <select value={cityA} onChange={e => setCityA(e.target.value)}>
            {CITIES.map(c => <option key={c.name} value={c.name}>{c.name}</option>)}
          </select>
        </label>

        <label>
          City B:{' '}
          <select value={cityB} onChange={e => setCityB(e.target.value)}>
            {CITIES.map(c => <option key={c.name} value={c.name}>{c.name}</option>)}
          </select>
        </label>
      </div>

      {/* Total counts side by side */}
      <div style={{ display: 'flex', gap: '24px', marginBottom: '40px' }}>
        <div style={{ flex: 1, padding: '20px', border: '1px solid #e2e8f0', borderRadius: '6px', textAlign: 'center' }}>
          <div style={{ fontSize: '13px', color: '#718096', marginBottom: '4px' }}>{cityA}</div>
          <div style={{ fontSize: '32px', fontWeight: 600, color: '#4a90e2' }}>
            {statsA.total.toLocaleString()}
          </div>
          <div style={{ fontSize: '12px', color: '#718096' }}>total events</div>
        </div>
        <div style={{ flex: 1, padding: '20px', border: '1px solid #e2e8f0', borderRadius: '6px', textAlign: 'center' }}>
          <div style={{ fontSize: '13px', color: '#718096', marginBottom: '4px' }}>{cityB}</div>
          <div style={{ fontSize: '32px', fontWeight: 600, color: '#e67e22' }}>
            {statsB.total.toLocaleString()}
          </div>
          <div style={{ fontSize: '12px', color: '#718096' }}>total events</div>
        </div>
      </div>

      {/* Top 5 types side by side */}
      <div style={{ marginBottom: '40px' }}>
        <h3 style={{ marginBottom: '16px', fontSize: '16px', color: '#2d3748' }}>Top 5 incident categories</h3>
        <div style={{ display: 'flex', gap: '24px' }}>
          <div style={{ flex: 1 }}>
            <div style={{ fontSize: '13px', color: '#718096', marginBottom: '8px' }}>{cityA}</div>
            <ResponsiveContainer width="100%" height={220}>
              <BarChart data={statsA.top_types} layout="vertical" margin={{ left: 100, right: 20 }}>
                <XAxis type="number" tick={{ fontSize: 11 }} tickFormatter={v => `${(v/1000).toFixed(0)}k`} />
                <YAxis type="category" dataKey="type" tick={{ fontSize: 10 }} width={100} />
                <Tooltip formatter={v => v.toLocaleString()} />
                <Bar dataKey="count" fill="#4a90e2" />
              </BarChart>
            </ResponsiveContainer>
          </div>
          <div style={{ flex: 1 }}>
            <div style={{ fontSize: '13px', color: '#718096', marginBottom: '8px' }}>{cityB}</div>
            <ResponsiveContainer width="100%" height={220}>
              <BarChart data={statsB.top_types} layout="vertical" margin={{ left: 100, right: 20 }}>
                <XAxis type="number" tick={{ fontSize: 11 }} tickFormatter={v => `${(v/1000).toFixed(0)}k`} />
                <YAxis type="category" dataKey="type" tick={{ fontSize: 10 }} width={100} />
                <Tooltip formatter={v => v.toLocaleString()} />
                <Bar dataKey="count" fill="#e67e22" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Time series, two lines */}
      <div>
        <h3 style={{ marginBottom: '16px', fontSize: '16px', color: '#2d3748' }}>Events per month</h3>
        <ResponsiveContainer width="100%" height={300}>
          <LineChart data={mergedMonthly} margin={{ top: 10, right: 30, left: 0, bottom: 30 }}>
            <XAxis dataKey="period" tick={{ fontSize: 11 }} angle={-45} textAnchor="end" height={60} />
            <YAxis tick={{ fontSize: 11 }} tickFormatter={v => `${(v/1000).toFixed(0)}k`} />
            <Tooltip formatter={v => v?.toLocaleString() ?? '—'} />
            <Legend wrapperStyle={{ fontSize: '12px' }} />
            <Line type="monotone" dataKey={cityA} stroke="#4a90e2" strokeWidth={2} dot={{ r: 3 }} connectNulls={false} />
            <Line type="monotone" dataKey={cityB} stroke="#e67e22" strokeWidth={2} dot={{ r: 3 }} connectNulls={false} />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  )
}

function Stats({ eventType, year, dedupe }) {
  const [stats, setStats] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    const params = {}
    if (eventType) params.event_type = eventType
    if (year) params.year = year
    if (dedupe) params.dedupe = 'true'

    apiGet('/stats/by-type', params)
      .then(data => {
        setStats(data.data)
        setError(null)   // a good answer clears any earlier error
      })
      .catch(err => setError(err.message))
  }, [eventType, year, dedupe])   // re-fetch whenever a filter changes

  if (error) return <div>Error loading data: {error}</div>
  if (stats === null) return <div>Loading...</div>

  return (
    <div>
      <h2>{dedupe ? 'Unique incidents' : 'Calls'} by category</h2>
      <ul>
        {stats.map(row => (
          <li key={row.type}>
            <strong>{row.type}</strong>: {row.count.toLocaleString()}
          </li>
        ))}
      </ul>
    </div>
  )
}

function MapBoundsWatcher({ onBoundsChanged }) {
  const map = useMap()

  useEffect(() => {
    if (!map) return

    let timeoutId = null
    let lastBoundsKey = null

    const fireUpdate = () => {
      const bounds = map.getBounds()
      if (!bounds) return
      const sw = bounds.getSouthWest()
      const ne = bounds.getNorthEast()

      const key = `${sw.lat().toFixed(4)},${sw.lng().toFixed(4)},${ne.lat().toFixed(4)},${ne.lng().toFixed(4)}`
      if (key === lastBoundsKey) return
      lastBoundsKey = key

      onBoundsChanged({
        min_lat: sw.lat(),
        max_lat: ne.lat(),
        min_lon: sw.lng(),
        max_lon: ne.lng(),
        zoom: map.getZoom(),   // used by danger mode to show only "high" cells when zoomed out
      })
    }

    const listener = map.addListener('idle', () => {
      if (timeoutId) clearTimeout(timeoutId)
      timeoutId = setTimeout(fireUpdate, 150)
    })

    return () => {
      listener.remove()
      if (timeoutId) clearTimeout(timeoutId)
    }
  }, [map, onBoundsChanged])

  return null
}

function MapClickHandler({ onMapClick }) {
  const map = useMap()

  useEffect(() => {
    if (!map) return
    const listener = map.addListener('click', (e) => {
      onMapClick({ lat: e.latLng.lat(), lng: e.latLng.lng() })
    })
    return () => listener.remove()
  }, [map, onMapClick])

  return null
}

// Colours for danger-zone levels (also used in the legend under the controls).
const DANGER_COLORS = { high: '#dc2626', elevated: '#f97316' }

// Below this zoom (roughly: wider than one city) danger mode asks only for
// "high" cells. Zoomed out over all of Lithuania "elevated" adds thousands of
// rectangles, which makes the map slow.
const MIN_ZOOM_FOR_ELEVATED = 10

// One coloured rectangle. Heatmap cells are square (cellSize); danger cells are
// ~500 m and not square in degrees, so they pass latSize/lonSize from the server.
function HeatmapCell({ cell, cellSize, latSize = cellSize, lonSize = cellSize, maxCount }) {
  const map = useMap()

  useEffect(() => {
    if (!map) return

    let color
    if (cell.level) {
      color = DANGER_COLORS[cell.level] ?? DANGER_COLORS.elevated   // danger cell
    } else {
      const intensity = maxCount > 0 ? cell.count / maxCount : 0
      const hue = (1 - intensity) * 60   // 60 = yellow, 0 = red
      color = `hsl(${hue}, 100%, 50%)`
    }

    const rectangle = new window.google.maps.Rectangle({
      bounds: {
        south: cell.cell_lat - latSize / 2,
        north: cell.cell_lat + latSize / 2,
        west: cell.cell_lon - lonSize / 2,
        east: cell.cell_lon + lonSize / 2,
      },
      strokeWeight: 0,
      fillColor: color,
      fillOpacity: 0.5,
      zIndex: cell.level === 'high' ? 2 : 1,   // red above orange
      map: map,
      clickable: false,
    })

    return () => rectangle.setMap(null)
  }, [map, cell, latSize, lonSize, maxCount])

  return null
}

function TrafficLayerControl({ enabled }) {
  const map = useMap()

  useEffect(() => {
    if (!map || !enabled) return

    const trafficLayer = new window.google.maps.TrafficLayer()
    trafficLayer.setMap(map)

    return () => trafficLayer.setMap(null)
  }, [map, enabled])

  return null
}

function PredictionPanel({ prediction, loading, error, onClose }) {
  if (!prediction && !loading && !error) return null

  const historical = prediction?.historical
  const predicted = prediction?.predicted

  const histData = historical?.data || []
  const histMax = histData.length > 0 ? Math.max(...histData.map(d => d.count)) : 0

  const predData = predicted?.data || []
  const predMax = predData.length > 0 ? Math.max(...predData.map(d => d.probability)) : 0

  return (
    <div style={{
      position: 'fixed',
      top: '20px',
      right: '20px',
      width: '360px',
      backgroundColor: 'white',
      padding: '16px',
      borderRadius: '8px',
      boxShadow: '0 2px 12px rgba(0, 0, 0, 0.15)',
      zIndex: 1000,
      fontFamily: 'sans-serif',
      maxHeight: '85vh',
      overflowY: 'auto',
    }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '12px' }}>
        <strong>Incident analysis at this point</strong>
        <button
          onClick={onClose}
          style={{ border: 'none',
            background: 'transparent',
            cursor: 'pointer', 
            fontSize: '18px',
            color: '#000000',
          }}
        >×</button>
      </div>

      {loading && <div style={{ fontSize: '13px', color: '#666' }}>Loading...</div>}
      {error && <div style={{ color: 'red', fontSize: '13px' }}>Error: {error}</div>}

      {prediction && (
        <>
          <div style={{ marginBottom: '20px' }}>
            <div style={{ fontSize: '13px', fontWeight: 'bold', marginBottom: '8px' }}>
              Nearby historical events
            </div>

            {histData.length === 0 ? (
              <div style={{ fontSize: '12px', color: '#666' }}>
                No events within {historical?.radius_m || 500}m of this point.
              </div>
            ) : (
              <>
                <div style={{ fontSize: '11px', color: '#666', marginBottom: '8px' }}>
                  Based on <strong>{historical.total.toLocaleString()}</strong> events within {historical.radius_m}m. Top 3 types:
                </div>
                {histData.map((item, i) => (
                  <div key={i} style={{ marginBottom: '8px' }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '12px' }}>
                      <span>{item.type}</span>
                      <span><strong>{item.count.toLocaleString()}</strong></span>
                    </div>
                    <div style={{ height: '7px', backgroundColor: '#eee', borderRadius: '4px', overflow: 'hidden', marginTop: '2px' }}>
                      <div style={{
                        height: '100%',
                        width: `${(item.count / histMax) * 100}%`,
                        backgroundColor: '#4a90e2',
                      }} />
                    </div>
                  </div>
                ))}
              </>
            )}
          </div>

          <div style={{ borderTop: '1px solid #eee', marginBottom: '14px' }} />

          <div>
            <div style={{ fontSize: '13px', fontWeight: 'bold', marginBottom: '8px' }}>
              Model prediction
            </div>
            <div style={{ fontSize: '11px', color: '#666', marginBottom: '8px' }}>
              From a classifier trained on 1.35M events. Top 3 most likely types:
            </div>
            {predData.map((item, i) => (
              <div key={i} style={{ marginBottom: '8px' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '12px' }}>
                  <span>{item.type}</span>
                  <span><strong>{(item.probability * 100).toFixed(1)}%</strong></span>
                </div>
                <div style={{ height: '7px', backgroundColor: '#eee', borderRadius: '4px', overflow: 'hidden', marginTop: '2px' }}>
                  <div style={{
                    height: '100%',
                    width: `${(item.probability / predMax) * 100}%`,
                    backgroundColor: '#e67e22',
                  }} />
                </div>
              </div>
            ))}
          </div>
        </>
      )}
    </div>
  )
}

function Analytics({ dedupe }) {
  const [byMonth, setByMonth] = useState(null)
  const [byHigherType, setByHigherType] = useState(null)
  const [byYearAndType, setByYearAndType] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    // Same "Count" choice as the rest of the app: all calls, or unique incidents
    const params = dedupe ? { dedupe: 'true' } : {}
    Promise.all([
      apiGet('/stats/by-month', params),
      apiGet('/stats/by-higher-type', params),
      apiGet('/stats/by-year-and-type', params),
    ])
      .then(([month, higher, yearType]) => {
        setByMonth(month.data)
        setByHigherType(higher.data)
        setByYearAndType(yearType)
        setError(null)   // a good answer clears any earlier error
      })
      .catch(err => setError(err.message))
  }, [dedupe])

  if (error) return <div>Error: {error}</div>
  if (!byMonth || !byHigherType || !byYearAndType) return <div>Loading analytics...</div>

  // Color palette
  const colors = ['#4a90e2', '#e67e22', '#27ae60', '#9b59b6', '#e74c3c', '#16a085', '#f39c12', '#34495e']

  const top10Types = byHigherType.slice(0, 10)

  // Word used in the chart titles, so they say what is being counted
  const unit = dedupe ? 'Unique incidents' : 'Calls'

  return (
    <div>
      <h2 style={{ marginTop: 0, marginBottom: '8px', color: '#1a202c' }}>Data analysis</h2>
      <p style={{ marginTop: 0, marginBottom: '32px', color: '#718096', fontSize: '14px' }}>
        Aggregate views of the 1.97 million 112 calls in our dataset.
      </p>

      {/* Chart 1: Events per month */}
      <section style={{ marginBottom: '40px' }}>
        <h3 style={{ marginBottom: '4px', fontSize: '16px', color: '#2d3748' }}>
          {unit} per month
        </h3>
        <p style={{ marginTop: 0, marginBottom: '16px', fontSize: '12px', color: '#718096' }}>
          Gaps in the line indicate months removed by our data quality filter (Sept-Nov 2022, plus Sept 2021 partial).
        </p>
        <ResponsiveContainer width="100%" height={280}>
          <LineChart data={byMonth} margin={{ top: 10, right: 30, left: 0, bottom: 20 }}>
            <XAxis dataKey="period" tick={{ fontSize: 11 }} angle={-45} textAnchor="end" height={60} />
            <YAxis tick={{ fontSize: 11 }} tickFormatter={v => `${(v/1000).toFixed(0)}k`} />
            <Tooltip formatter={value => value.toLocaleString()} />
            <Line type="monotone" dataKey="count" stroke="#4a90e2" strokeWidth={2} dot={{ r: 4 }} connectNulls={false} />
          </LineChart>
        </ResponsiveContainer>
      </section>

      {/* Chart 2: Top 10 higher-level types */}
      <section style={{ marginBottom: '40px' }}>
        <h3 style={{ marginBottom: '4px', fontSize: '16px', color: '#2d3748' }}>
          {unit} by category
        </h3>
        <p style={{ marginTop: 0, marginBottom: '16px', fontSize: '12px', color: '#718096' }}>
          Top 10 higher-level incident categories. Medical and police account for most calls.
        </p>
        <ResponsiveContainer width="100%" height={320}>
          <BarChart data={top10Types} layout="vertical" margin={{ top: 10, right: 30, left: 140, bottom: 5 }}>
            <XAxis type="number" tick={{ fontSize: 11 }} tickFormatter={v => `${(v/1000).toFixed(0)}k`} />
            <YAxis type="category" dataKey="type" tick={{ fontSize: 11 }} width={140} />
            <Tooltip formatter={value => value.toLocaleString()} />
            <Bar dataKey="count" fill="#4a90e2" />
          </BarChart>
        </ResponsiveContainer>
      </section>

      {/* Chart 3: Category share donut */}
      <section style={{ marginBottom: '40px' }}>
        <h3 style={{ marginBottom: '4px', fontSize: '16px', color: '#2d3748' }}>
          Category distribution
        </h3>
        <p style={{ marginTop: 0, marginBottom: '16px', fontSize: '12px', color: '#718096' }}>
          Share of all {unit.toLowerCase()} by higher-level category.
        </p>
        <ResponsiveContainer width="100%" height={320}>
          <PieChart>
            <Pie
              data={top10Types}
              dataKey="count"
              nameKey="type"
              cx="50%"
              cy="50%"
              outerRadius={120}
              innerRadius={60}
              label={false}
            >
              {top10Types.map((_, i) => (
                <Cell key={i} fill={colors[i % colors.length]} />
              ))}
            </Pie>
            <Tooltip formatter={value => value.toLocaleString()} />
            <Legend wrapperStyle={{ fontSize: '11px' }} />
          </PieChart>
        </ResponsiveContainer>
      </section>

      {/* Chart 4: Year-over-year */}
      <section style={{ marginBottom: '20px' }}>
        <h3 style={{ marginBottom: '4px', fontSize: '16px', color: '#2d3748' }}>
          Year-over-year by category ({unit.toLowerCase()})
        </h3>
        <p style={{ marginTop: 0, marginBottom: '16px', fontSize: '12px', color: '#718096' }}>
          Top 5 categories compared across 2021 (partial), 2022 (partial), 2023 (partial). Absolute counts shown.
        </p>
        <ResponsiveContainer width="100%" height={320}>
          <BarChart data={byYearAndType.data} margin={{ top: 10, right: 30, left: 0, bottom: 5 }}>
            <XAxis dataKey="year" tick={{ fontSize: 11 }} />
            <YAxis tick={{ fontSize: 11 }} tickFormatter={v => `${(v/1000).toFixed(0)}k`} />
            <Tooltip formatter={value => value.toLocaleString()} />
            <Legend wrapperStyle={{ fontSize: '11px' }} />
            {byYearAndType.types.map((type, i) => (
              <Bar key={type} dataKey={type} fill={colors[i % colors.length]} />
            ))}
          </BarChart>
        </ResponsiveContainer>
      </section>
    </div>
  )
}

function MapView({ eventType, year, dedupe }) {
  const apiKey = import.meta.env.VITE_GOOGLE_MAPS_API_KEY
  const [events, setEvents] = useState([])
  const [truncated, setTruncated] = useState(false)   // true = server had more pins than our limit
  const [cells, setCells] = useState([])
  const [bounds, setBounds] = useState(null)
  const [viewMode, setViewMode] = useState('pins')
  const [cellSize, setCellSize] = useState(0.05)
  // Danger cells come in a fixed size chosen by the server (~500 m).
  const [dangerSize, setDangerSize] = useState({ lat: 0.005, lon: 0.008 })
  const [error, setError] = useState(null)

  const [trafficEnabled, setTrafficEnabled] = useState(false)
  const [showForecast, setShowForecast] = useState(false)   // forecast chart for the visible area

  const [prediction, setPrediction] = useState(null)
  const [predictionLoading, setPredictionLoading] = useState(false)
  const [predictionError, setPredictionError] = useState(null)

  useEffect(() => {
    if (!bounds) return

    // The visible map area, shared by all three modes
    const area = {
      min_lat: bounds.min_lat,
      max_lat: bounds.max_lat,
      min_lon: bounds.min_lon,
      max_lon: bounds.max_lon,
    }
    // Filters from the top bar (event type, year, count)
    const filters = {}
    if (eventType) filters.event_type = eventType
    if (year) filters.year = year
    if (dedupe) filters.dedupe = 'true'

    if (viewMode === 'pins') {
      apiGet('/events', { ...area, ...filters, limit: 100 })
        .then(data => {
          setEvents(data.data)
          setTruncated(Boolean(data.truncated))
          setError(null)   // clear an old error, otherwise one failure would stick forever
        })
        .catch(err => setError(err.message))
    } else if (viewMode === 'heatmap') {
      apiGet('/heatmap', { ...area, ...filters, cell_size: cellSize })
        .then(data => {
          setCells(data.data)
          setError(null)
        })
        .catch(err => setError(err.message))
    } else if (viewMode === 'danger') {
      // No event_type here: danger mode uses its own "violence" group by default.
      // Always unique incidents (the server ranks cells by COUNT(DISTINCT cluster_id)).
      const params = { ...area }
      if (year) params.year = year
      if (bounds.zoom < MIN_ZOOM_FOR_ELEVATED) params.level = 'high'

      apiGet('/danger-zones', params)
        .then(data => {
          setCells(data.data)
          setDangerSize({ lat: data.cell_lat_size, lon: data.cell_lon_size })
          setError(null)
        })
        .catch(err => setError(err.message))
    }
  }, [bounds, eventType, year, dedupe, viewMode, cellSize])   // bounds includes zoom

  const handleMapClick = ({ lat, lng }) => {
    setPredictionLoading(true)
    setPrediction(null)
    setPredictionError(null)

    Promise.all([
      apiGet('/historical-near-point', { lat, lon: lng, radius_m: 500 }),
      apiGet('/predict', { lat, lon: lng, month: 6, year: 2022 }),
    ])
      .then(([historical, predicted]) => {
        setPrediction({ historical, predicted })
        setPredictionLoading(false)
      })
      .catch(err => {
        setPredictionError(err.message)
        setPredictionLoading(false)
      })
  }

  if (!apiKey) return <div>Missing VITE_GOOGLE_MAPS_API_KEY in .env.</div>

  const maxCount = cells.reduce((acc, c) => Math.max(acc, c.count), 0)

  return (
    <div>
      <PredictionPanel
        prediction={prediction}
        loading={predictionLoading}
        error={predictionError}
        onClose={() => setPrediction(null)}
      />

      <div style={{ marginBottom: '10px', display: 'flex', gap: '15px', alignItems: 'center' }}>
        <label>
          <input type="radio" name="mode" value="pins"
                 checked={viewMode === 'pins'}
                 onChange={() => setViewMode('pins')} /> Pins
        </label>
        
        <label>
          <input type="radio" name="mode" value="danger"
                checked={viewMode === 'danger'}
                onChange={() => setViewMode('danger')} /> Danger zones
        </label>

        <label>
          <input type="radio" name="mode" value="heatmap"
                 checked={viewMode === 'heatmap'}
                 onChange={() => setViewMode('heatmap')} /> Heatmap
        </label>

        <label>
          <input
              type="checkbox"
              checked={trafficEnabled}
              onChange={e => setTrafficEnabled(e.target.checked)}
          /> Traffic
        </label>

        {viewMode === 'heatmap' && (
          <label>
            Cell size:{' '}
            <select value={cellSize} onChange={e => setCellSize(parseFloat(e.target.value))}>
              <option value="0.01">Fine (~1 km)</option>
              <option value="0.05">Medium (~5 km)</option>
              <option value="0.1">Coarse (~10 km)</option>
            </select>
          </label>
        )}
        <label>
          <input
              type="checkbox"
              checked={showForecast}
              onChange={e => setShowForecast(e.target.checked)}
          /> Forecast for this area
        </label>

        <span>
          {viewMode === 'pins'
            ? `${events.length} ${dedupe ? 'incidents' : 'calls'} shown`
            : `${cells.length} cells shown`}
        </span>
        {viewMode === 'pins' && truncated && (
          <span style={{ color: '#b45309' }}>(limit reached — zoom in to see all)</span>
        )}
      </div>

      {viewMode === 'danger' && (
        <div style={{ fontSize: '13px', color: '#4a5568', marginBottom: '10px', display: 'flex', gap: '15px', flexWrap: 'wrap' }}>
          <span><span style={{ display: 'inline-block', width: 12, height: 12, background: DANGER_COLORS.high, marginRight: 5 }} />High (top 1% of ~500 m cells)</span>
          <span><span style={{ display: 'inline-block', width: 12, height: 12, background: DANGER_COLORS.elevated, marginRight: 5 }} />Elevated (top 5%) — zoom in to see</span>
          <span>Unique violent incidents per month. Shows where incidents concentrate, not per-person risk.</span>
        </div>
      )}

      {/* Show the error above the map instead of replacing the map,
          so you can still pan/zoom and the next request can succeed. */}
      {error && <div style={{ color: '#c53030', marginBottom: '10px' }}>Error loading data: {error}</div>}

      <APIProvider apiKey={apiKey}>
        <Map
          style={{ width: '100%', height: '600px' }}
          defaultCenter={{ lat: 54.69, lng: 25.28 }}
          defaultZoom={11}
          mapId="lt112-map"
        >
          <MapBoundsWatcher onBoundsChanged={setBounds} />
          <MapClickHandler onMapClick={handleMapClick} />
          <TrafficLayerControl enabled={trafficEnabled} />

          {/* Pin hover text. In "Unique incidents" mode one pin can stand for several calls. */}
          {viewMode === 'pins' && events.map(event => (
            <AdvancedMarker
              key={event.object_id ?? event.cluster_id ?? `${event.latitude},${event.longitude}`}
              position={{ lat: event.latitude, lng: event.longitude }}
              title={`${event.higher_level_incident_type}\n${event.lower_level_incident_type}\n${event.year}-${event.month}` +
                     (event.calls > 1 ? `\n${event.calls} calls about this incident` : '')}
            />
          ))}

          {(viewMode === 'heatmap' || viewMode === 'danger') && cells.map(cell => (
            <HeatmapCell
              key={`${cell.cell_lat},${cell.cell_lon}`}
              cell={cell}
              cellSize={cellSize}
              latSize={viewMode === 'danger' ? dangerSize.lat : cellSize}
              lonSize={viewMode === 'danger' ? dangerSize.lon : cellSize}
              maxCount={maxCount}
            />
          ))}
        </Map>
      </APIProvider>

      {/* Only once bounds are known: bounds=null would mean "all of Lithuania". */}
      {showForecast && bounds && (
        <div style={{ marginTop: '24px', paddingTop: '20px', borderTop: '1px solid #e2e8f0' }}>
          <Forecast eventType={eventType} bounds={bounds} />
        </div>
      )}
    </div>
  )
}

function App() {
  const [eventType, setEventType] = useState('')
  const [year, setYear] = useState('')
  const [dedupe, setDedupe] = useState(false)   // false = count every call, true = count unique incidents
  const [allTypes, setAllTypes] = useState([])
  // Start with the years we know about, so the dropdown still works if /years fails
  const [allYears, setAllYears] = useState([2021, 2022, 2023])

  // Load the dropdown choices once, when the page opens.
  useEffect(() => {
    apiGet('/stats/by-type')
      .then(data => setAllTypes(data.data.map(row => row.type)))
      .catch(() => setAllTypes([]))

    // Ask the backend which years exist, so we don't hard-code them.
    // If it fails we simply keep the default list above.
    apiGet('/years')
      .then(data => {
        if (Array.isArray(data.data) && data.data.length > 0) setAllYears(data.data)
      })
      .catch(() => {})
  }, [])

  return (
    <BrowserRouter>
      <div style={{
        minHeight: '100vh',
        backgroundColor: '#f7fafc',
        fontFamily: '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif',
        color: '#2d3748',
      }}>
        {/* Full-width header bar */}
        <header style={{
          backgroundColor: '#1a202c',
          borderBottom: '3px solid #4a90e2',
          padding: '20px 0',
        }}>
          <div style={{
            maxWidth: '1400px',
            margin: '0 auto',
            padding: '0 32px',
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            flexWrap: 'wrap',
            gap: '12px',
          }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '14px' }}>
              <div style={{
                width: '8px',
                height: '32px',
                backgroundColor: '#4a90e2',
                borderRadius: '2px',
              }} />
              <div>
                <h1 style={{
                  margin: 0,
                  fontSize: '22px',
                  fontWeight: 700,
                  color: '#ffffff',
                  letterSpacing: '-0.01em',
                }}>
                  Lithuania 112 Events
                </h1>
                <div style={{
                  fontSize: '12px',
                  color: '#a0aec0',
                  marginTop: '2px',
                  letterSpacing: '0.02em',
                }}>
                  Emergency event analytics, 2021-2023, 1.97 million calls
                </div>
              </div>
            </div>

            
              <a href="https://github.com/panthare1/datascience"
              target="_blank"
              rel="noopener noreferrer"
              style={{
                fontSize: '13px',
                color: '#e2e8f0',
                textDecoration: 'none',
                padding: '8px 14px',
                border: '1px solid #4a5568',
                borderRadius: '4px',
                fontWeight: 500,
              }}
            >
              GitHub
            </a>
          </div>
        </header>

        {/* Main content area */}
        <main style={{
          maxWidth: '1400px',
          margin: '0 auto',
          padding: '28px 32px',
        }}>
          <div style={{
            backgroundColor: '#ffffff',
            border: '1px solid #e2e8f0',
            borderRadius: '6px',
            padding: '24px',
          }}>
            <nav style={{ marginBottom: '20px', display: 'flex', gap: '20px' }}>
              <Link to="/stats" style={{ color: '#4a90e2', textDecoration: 'none', fontWeight: 500 }}>Stats</Link>
              <Link to="/analytics" style={{ color: '#4a90e2', textDecoration: 'none', fontWeight: 500 }}>Analytics</Link>
              <Link to="/forecast" style={{ color: '#4a90e2', textDecoration: 'none', fontWeight: 500 }}>Forecast</Link>
              <Link to="/compare" style={{ color: '#4a90e2', textDecoration: 'none', fontWeight: 500 }}>Compare</Link>
              <Link to="/map" style={{ color: '#4a90e2', textDecoration: 'none', fontWeight: 500 }}>Map</Link>
            </nav>

            <div style={{ marginBottom: '20px', display: 'flex', gap: '15px', alignItems: 'center' }}>
              <label>
                Event type:{' '}
                <select value={eventType} onChange={e => setEventType(e.target.value)}>
                  <option value="">All types</option>
                  {allTypes.map(type => (
                    <option key={type} value={type}>{type}</option>
                  ))}
                </select>
              </label>

              <label>
                Year:{' '}
                <select value={year} onChange={e => setYear(e.target.value)}>
                  <option value="">All years</option>
                  {allYears.map(y => (
                    <option key={y} value={y}>{y}</option>
                  ))}
                </select>
              </label>

              <label title="Several people often call 112 about the same incident. 'Unique incidents' merges those duplicate calls.">
                Count:{' '}
                <select value={dedupe ? 'unique' : 'calls'} onChange={e => setDedupe(e.target.value === 'unique')}>
                  <option value="calls">All calls</option>
                  <option value="unique">Unique incidents</option>
                </select>
              </label>
            </div>

            <Routes>
              <Route path="/" element={<Stats eventType={eventType} year={year} dedupe={dedupe} />} />
              <Route path="/analytics" element={<Analytics dedupe={dedupe} />} />
              <Route path="/stats" element={<Stats eventType={eventType} year={year} dedupe={dedupe} />} />
              {/* bounds={null} = forecast for all of Lithuania */}
              <Route path="/forecast" element={<Forecast eventType={eventType} bounds={null} />} />
              <Route path="/compare" element={<Compare />} />
              <Route path="/map" element={<MapView eventType={eventType} year={year} dedupe={dedupe} />} />
            </Routes>
          </div>
        </main>
      </div>
    </BrowserRouter>
  )
}
export default App