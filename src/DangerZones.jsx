import { useEffect, useState } from 'react'
import { useMap } from '@vis.gl/react-google-maps'
import { apiGet } from './api'

// Colours for the two danger levels (same in the map and in the legend).
const LEVEL_COLORS = {
  high: '#dc2626',      // red
  elevated: '#f97316',  // orange
}

// Below this zoom level (roughly: wider than one city) only "high" cells are
// shown. Zoomed out over all of Lithuania there are ~6,600 cells, which is a lot
// of rectangles for the browser to draw; "high" alone is ~1,300.
const MIN_ZOOM_FOR_ELEVATED = 10

const LEVEL_LABELS = {
  high: 'High (top 1% of cells)',
  elevated: 'Elevated (top 5% of cells)',
}

// Builds the little popup shown when a cell is clicked.
// We create DOM nodes with textContent (instead of an HTML string) so that
// text like the event type name can never be interpreted as HTML.
function buildInfoContent(cell, eventType) {
  const box = document.createElement('div')
  box.style.fontFamily = 'sans-serif'
  box.style.fontSize = '13px'

  const lines = [
    [LEVEL_LABELS[cell.level] ?? cell.level, true],
    [`Type: ${eventType || 'All types'}`],
    [`Unique incidents: ${cell.incidents.toLocaleString()}`],
    [`Per month: ${cell.per_month.toFixed(1)}`],
    [`Percentile: ${cell.percentile.toFixed(1)}`],
  ]
  for (const [text, bold] of lines) {
    const line = document.createElement('div')
    line.textContent = text
    if (bold) {
      line.style.fontWeight = 'bold'
      line.style.color = LEVEL_COLORS[cell.level]
    }
    box.appendChild(line)
  }
  return box
}

// Draws danger-zone cells on the map. Must be placed INSIDE <Map>.
// Props:
//   bounds    - { min_lat, max_lat, min_lon, max_lon } of the visible map
//   eventType - higher-level type name, or '' for all types
//   enabled   - false = draw nothing and fetch nothing
//   onError   - optional function(message) to show fetch errors in the page
export function DangerZoneLayer({ bounds, eventType, enabled, onError }) {
  const map = useMap()
  // The last answer from the server: { cells, cellLatSize, cellLonSize }
  const [result, setResult] = useState(null)

  // 1) Fetch the cells whenever the map moves or the type changes.
  useEffect(() => {
    if (!enabled || !bounds || !map) return

    // If the user pans again before this answer arrives, ignore the old answer
    // so a slow request can't overwrite a newer one.
    let cancelled = false

    const params = {
      min_lat: bounds.min_lat,
      max_lat: bounds.max_lat,
      min_lon: bounds.min_lon,
      max_lon: bounds.max_lon,
    }
    if (eventType) params.event_type = eventType   // '' = ALL (the server's default)
    // bounds changes after every pan/zoom, so the zoom read here is always current.
    if (map.getZoom() < MIN_ZOOM_FOR_ELEVATED) params.level = 'high'

    apiGet('/danger-zones', params)
      .then(data => {
        if (cancelled) return
        setResult({
          cells: data.data,
          cellLatSize: data.cell_lat_size,
          cellLonSize: data.cell_lon_size,
        })
        if (onError) onError(null)   // a good answer clears an old error
      })
      .catch(err => {
        if (cancelled) return
        // HTTP 503 means danger.db was not built yet (run build_danger_zones.py).
        if (onError) onError(err.message)
        else console.warn('Danger zones:', err.message)
      })

    return () => { cancelled = true }
  }, [enabled, bounds, eventType, onError, map])

  // 2) Draw one rectangle per cell. Everything created here is removed in the
  //    cleanup function, which React runs before the next draw and on unmount.
  useEffect(() => {
    // When disabled we simply draw nothing (no setState needed).
    if (!map || !enabled || !result) return

    const google = window.google
    const infoWindow = new google.maps.InfoWindow()   // one shared popup
    const halfLat = result.cellLatSize / 2
    const halfLon = result.cellLonSize / 2

    const rectangles = result.cells.map(cell => {
      const color = LEVEL_COLORS[cell.level] ?? LEVEL_COLORS.elevated
      const rectangle = new google.maps.Rectangle({
        // cell_lat / cell_lon are the cell CENTRE, so go half a cell each way.
        bounds: {
          south: cell.cell_lat - halfLat,
          north: cell.cell_lat + halfLat,
          west: cell.cell_lon - halfLon,
          east: cell.cell_lon + halfLon,
        },
        strokeColor: color,
        strokeWeight: 1,
        strokeOpacity: 0.9,
        fillColor: color,
        fillOpacity: 0.35,
        clickable: true,
        zIndex: cell.level === 'high' ? 2 : 1,   // red drawn above orange
        map,
      })

      rectangle.addListener('click', () => {
        infoWindow.setContent(buildInfoContent(cell, eventType))
        infoWindow.setPosition({ lat: cell.cell_lat, lng: cell.cell_lon })
        infoWindow.open({ map })
      })
      return rectangle
    })

    return () => {
      infoWindow.close()
      for (const rectangle of rectangles) {
        google.maps.event.clearInstanceListeners(rectangle)   // remove the click listener
        rectangle.setMap(null)                                // remove it from the map
      }
    }
  }, [map, enabled, result, eventType])

  return null
}

// Small legend to show next to (not inside) the map.
export function DangerLegend() {
  const swatch = color => ({
    display: 'inline-block',
    width: '14px',
    height: '14px',
    marginRight: '5px',
    verticalAlign: 'middle',
    background: color,
    opacity: 0.7,
    border: `1px solid ${color}`,
  })

  return (
    <div style={{ fontSize: '13px', display: 'flex', gap: '15px', alignItems: 'center', flexWrap: 'wrap' }}>
      <span><span style={swatch(LEVEL_COLORS.high)} />{LEVEL_LABELS.high}</span>
      <span><span style={swatch(LEVEL_COLORS.elevated)} />{LEVEL_LABELS.elevated} — zoom in to see</span>
      <span style={{ color: '#555' }}>
        ~500 m cells ranked by unique incidents per month (min. 10 incidents).
        Shows where incidents concentrate, not per-person risk.
      </span>
    </div>
  )
}
