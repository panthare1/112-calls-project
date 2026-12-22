import { useState, useEffect } from 'react'
import { BrowserRouter, Routes, Route, Link } from 'react-router-dom'
import { APIProvider, Map, AdvancedMarker, useMap } from '@vis.gl/react-google-maps'
import { apiGet } from './api'
import { DangerZoneLayer, DangerLegend } from './DangerZones'
import { Forecast } from './Forecast'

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
  }, [eventType, year, dedupe])   // <-- re-fetch whenever filters change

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

function HeatmapCell({ cell, cellSize, maxCount }) {
  const map = useMap()

  useEffect(() => {
    if (!map) return

    const intensity = maxCount > 0 ? cell.count / maxCount : 0
    const hue = (1 - intensity) * 60   // 60 = yellow, 0 = red
    const color = `hsl(${hue}, 100%, 50%)`

    const halfSize = cellSize / 2
    const rectangle = new window.google.maps.Rectangle({
      bounds: {
        south: cell.cell_lat - halfSize,
        north: cell.cell_lat + halfSize,
        west: cell.cell_lon - halfSize,
        east: cell.cell_lon + halfSize,
      },
      strokeWeight: 0,
      fillColor: color,
      fillOpacity: 0.5,
      map: map,
      clickable: false,
    })

    return () => rectangle.setMap(null)
  }, [map, cell, cellSize, maxCount])

  return null
}

function MapView({ eventType, year, dedupe }) {
  const apiKey = import.meta.env.VITE_GOOGLE_MAPS_API_KEY
  const [events, setEvents] = useState([])
  const [truncated, setTruncated] = useState(false)   // true = server had more pins than our limit
  const [cells, setCells] = useState([])
  const [bounds, setBounds] = useState(null)
  const [viewMode, setViewMode] = useState('pins')
  const [cellSize, setCellSize] = useState(0.05)
  const [error, setError] = useState(null)
  const [showDanger, setShowDanger] = useState(false)   // danger-zone overlay on/off
  const [showForecast, setShowForecast] = useState(false)   // forecast chart for the visible area

  useEffect(() => {
    if (!bounds) return

    // Filters shared by both modes
    const params = {
      min_lat: bounds.min_lat,
      max_lat: bounds.max_lat,
      min_lon: bounds.min_lon,
      max_lon: bounds.max_lon,
    }
    if (eventType) params.event_type = eventType
    if (year) params.year = year
    if (dedupe) params.dedupe = 'true'

    if (viewMode === 'pins') {
      apiGet('/events', { ...params, limit: 1000 })
        .then(data => {
          setEvents(data.data)
          setTruncated(Boolean(data.truncated))
          setError(null)   // clear an old error, otherwise one failure would stick forever
        })
        .catch(err => setError(err.message))
    } else {
      apiGet('/heatmap', { ...params, cell_size: cellSize })
        .then(data => {
          setCells(data.data)
          setTruncated(false)   // the "limit reached" note only applies to pins
          setError(null)
        })
        .catch(err => setError(err.message))
    }
  }, [bounds, eventType, year, dedupe, viewMode, cellSize])

  if (!apiKey) return <div>Missing VITE_GOOGLE_MAPS_API_KEY in .env.</div>

  const maxCount = cells.reduce((acc, c) => Math.max(acc, c.count), 0)

  return (
    <div>
      <div style={{ marginBottom: '10px', display: 'flex', gap: '15px', alignItems: 'center' }}>
        <label>
          <input type="radio" name="mode" value="pins"
                 checked={viewMode === 'pins'}
                 onChange={() => setViewMode('pins')} /> Pins
        </label>
        <label>
          <input type="radio" name="mode" value="heatmap"
                 checked={viewMode === 'heatmap'}
                 onChange={() => setViewMode('heatmap')} /> Heatmap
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
        <span>
          {viewMode === 'pins'
            ? `${events.length} ${dedupe ? 'incidents' : 'calls'} shown`
            : `${cells.length} cells shown`}
        </span>
        {viewMode === 'pins' && truncated && (
          <span style={{ color: '#b45309' }}>(limit reached — zoom in to see all)</span>
        )}
        <label>
          <input type="checkbox" checked={showDanger}
                 onChange={e => setShowDanger(e.target.checked)} /> Danger zones
        </label>
        <label>
          <input type="checkbox" checked={showForecast}
                 onChange={e => setShowForecast(e.target.checked)} /> Forecast for this area
        </label>
      </div>

      {showDanger && <DangerLegend />}

      {/* Show the error above the map instead of replacing the map,
          so you can still pan/zoom and the next request can succeed. */}
      {error && <div style={{ color: 'red', marginBottom: '10px' }}>Error loading data: {error}</div>}

      <APIProvider apiKey={apiKey}>
        <Map
          style={{ width: '100%', height: '600px' }}
          defaultCenter={{ lat: 54.69, lng: 25.28 }}
          defaultZoom={11}
          mapId="lt112-map"
        >
          <MapBoundsWatcher onBoundsChanged={setBounds} />
          <DangerZoneLayer bounds={bounds} eventType={eventType} enabled={showDanger} onError={setError} />

          {viewMode === 'pins' && events.map(event => (
            <AdvancedMarker
              key={event.object_id ?? `${event.latitude},${event.longitude}`}
              position={{ lat: event.latitude, lng: event.longitude }}
              title={`${event.higher_level_incident_type}\n${event.lower_level_incident_type}\n${event.year}-${event.month}` +
                     (event.calls > 1 ? `\n${event.calls} calls about this incident` : '')}
            />
          ))}

          {viewMode === 'heatmap' && cells.map(cell => (
            <HeatmapCell
              key={`${cell.cell_lat},${cell.cell_lon}`}
              cell={cell}
              cellSize={cellSize}
              maxCount={maxCount}
            />
          ))}
        </Map>
      </APIProvider>

      {/* Only once bounds are known: bounds=null would mean "all of Lithuania". */}
      {showForecast && bounds && (
        <div style={{ marginTop: '20px' }}>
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
  const [allYears, setAllYears] = useState([])

  // Load the dropdown choices once, when the page opens.
  useEffect(() => {
    apiGet('/stats/by-type')
      .then(data => setAllTypes(data.data.map(row => row.type)))
      .catch(() => setAllTypes([]))

    // Ask the backend which years exist, so we don't hard-code them.
    // If it fails, the list stays empty and only "All years" is shown.
    apiGet('/years')
      .then(data => setAllYears(data.data))
      .catch(() => setAllYears([]))
  }, [])

  return (
    <BrowserRouter>
      <div style={{ padding: '20px', fontFamily: 'sans-serif' }}>
        <h1>Lithuania 112 Events</h1>

        <nav style={{ marginBottom: '20px', display: 'flex', gap: '15px' }}>
          <Link to="/stats">Stats</Link>
          <Link to="/map">Map</Link>
          <Link to="/forecast">Forecast</Link>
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
          <Route path="/stats" element={<Stats eventType={eventType} year={year} dedupe={dedupe} />} />
          <Route path="/map" element={<MapView eventType={eventType} year={year} dedupe={dedupe} />} />
          <Route path="/forecast" element={<Forecast eventType={eventType} bounds={null} />} />
        </Routes>
      </div>
    </BrowserRouter>
  )
}

export default App