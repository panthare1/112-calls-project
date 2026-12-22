from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
import sqlite3
import joblib
from pathlib import Path
import json
import math
from functools import lru_cache

# ===== Predictor model loading =====
script_dir = Path(__file__).parent
print("Loading predictor model...")
predictor = joblib.load(script_dir / 'predictor.joblib')
predictor_classes = joblib.load(script_dir / 'predictor_classes.joblib')
print(f"  Loaded model with {len(predictor_classes)} classes")

app = FastAPI(title="Lithuania 112 Events API")
# Allow any origin during development.
# Tighten this before deploying publicly.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Extra endpoints that live in their own files:
#   danger.py   -> GET /danger-zones (needs danger.db, built by build_danger_zones.py)
#   forecast.py -> GET /forecast     (needs forecast.db, built by build_forecast.py)
# (/predict below is a different feature: the ML model that guesses the incident TYPE.)
from danger import router as danger_router
from forecast import router as forecast_router
app.include_router(danger_router)
app.include_router(forecast_router)

# Path next to this file, so the server works no matter which folder it starts in.
DB_PATH = (script_dir / "events.db").as_posix()

def query_db(sql, params=()):#reusable function. connects to db, prevents sql injection, returns list of dicts/clean json
    """Run a SQL query and return rows as a list of dicts."""
    # mode=ro opens the file read-only: the API never writes, and it also means
    # a typo in DB_PATH gives an error instead of silently creating an empty db.
    # timeout=10: if a build script is writing to the db at this moment, wait
    # up to 10 s for it to finish instead of failing with "database is locked".
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True, timeout=10)
    # Speed settings (only affect this connection, nothing is saved to the file):
    # mmap lets SQLite read the file straight from memory instead of copying it,
    # and a bigger cache keeps more index pages around during one big query.
    conn.execute("PRAGMA mmap_size = 1000000000")  # up to ~1 GB (the db is ~0.75 GB)
    conn.execute("PRAGMA cache_size = -200000")    # negative = size in KB, so ~200 MB
    conn.row_factory = sqlite3.Row #access columns by name
    cur = conn.cursor()#sql requires a cursor object
    cur.execute(sql, params)#to prevet sql injection, pass params as a separate argument instead of formatting into the string
    rows = [dict(row) for row in cur.fetchall()]#return list of dicts/clean json
    conn.close()#close
    return rows

def count_expr(dedupe):
    """SQL for "how many?".
    dedupe=False -> count every call (row).
    dedupe=True  -> count unique incidents: duplicate calls share a cluster_id,
    single calls each have their own 'noise-N' id, so COUNT(DISTINCT cluster_id)
    counts each real incident once. Rows with NULL cluster_id (training/admin
    calls, operator-marked duplicates) are skipped because COUNT ignores NULLs."""
    return "COUNT(DISTINCT e.cluster_id)" if dedupe else "COUNT(*)"

# Cell sizes that build_heatmap_cache.py precomputes (must match its CELL_SIZES).
PRECOMPUTED_CELL_SIZES = (0.01, 0.05, 0.1)

# Used by /events?dedupe=true. Singletons ('noise-N') are always their own
# incident; for real clusters, the idx_cluster index makes these lookups fast.
FIRST_CALL_OF_CLUSTER = """(e.cluster_id LIKE 'noise-%'
    OR e.rowid = (SELECT MIN(x.rowid) FROM events x WHERE x.cluster_id = e.cluster_id))"""
CALLS_IN_CLUSTER = """CASE WHEN e.cluster_id LIKE 'noise-%' THEN 1
    ELSE (SELECT COUNT(*) FROM events x WHERE x.cluster_id = e.cluster_id) END"""


# ===== Per-city stats cache =====
# ===== Per-city stats cache (loaded from disk, see precompute_cities.py) =====
print("Loading city stats cache...")
with open(script_dir / 'city_stats.json', 'r', encoding='utf-8') as f:
    city_stats_cache = json.load(f)
print(f"  Loaded {len(city_stats_cache)} cities from cache")


#endpoints
@app.get("/")
def home():
    return {"status": "ok", "message": "112 Events API is running"}

@app.get("/years")
def list_years():
    """Distinct years in the data, oldest first (e.g. for a year dropdown).
    Fast because SQLite reads them straight from the idx_year_month index."""
    rows = query_db("SELECT DISTINCT year FROM events ORDER BY year")
    return {"data": [row["year"] for row in rows]}

@app.get("/stats/by-type")
def stats_by_type(
    event_type: str = Query(None),
    year: int = Query(None),
    dedupe: bool = Query(False, description="Count unique incidents (clusters) instead of calls"),
):
    """Total event counts grouped by higher-level type. Optionally filtered.
    Speed: the indexes idx_type_cluster (type, cluster_id) and
    idx_year_type_cluster (year, type, cluster_id) hold every column this query
    needs, so SQLite answers from the small index and never opens the big table."""
    sql = f"""
        SELECT higher_level_incident_type AS type, {count_expr(dedupe)} AS count
        FROM events e
        WHERE 1=1
    """
    params = []

    if event_type is not None:
        sql += " AND higher_level_incident_type = ?"
        params.append(event_type)
    if year is not None:
        sql += " AND year = ?"
        params.append(year)

    # ", type" breaks ties (e.g. several types with 0) so the order is always the same
    sql += " GROUP BY higher_level_incident_type ORDER BY count DESC, type"

    rows = query_db(sql, tuple(params))
    return {"data": rows}

@app.get("/heatmap")
def heatmap_data(
    min_lat: float = Query(..., description="South edge of the map"),
    max_lat: float = Query(..., description="North edge of the map"),
    min_lon: float = Query(..., description="West edge of the map"),
    max_lon: float = Query(..., description="East edge of the map"),
    cell_size: float = Query(0.05, description="Grid cell size in degrees (~5km at this latitude)"),
    event_type: str = Query(None),
    year: int = Query(None),
    dedupe: bool = Query(False, description="Count unique incidents (clusters) instead of calls"),
):
    """aggregate event counts into a grid for heatmap visualization.

    Speed: for the three cell sizes the map offers, the counts are read from
    the precomputed heat_cells table (see build_heatmap_cache.py): the whole
    country goes from ~3-8 s to well under 1 s. Any other cell size, or a db
    without that table, uses the live query below. Both give identical results."""
    if cell_size in PRECOMPUTED_CELL_SIZES:
        try:
            rows = cached_heatmap(min_lat, max_lat, min_lon, max_lon,
                                  cell_size, event_type, year, dedupe)
            return {"count": len(rows), "cell_size": cell_size, "data": rows}
        except sqlite3.OperationalError:
            pass  # heat_cells table not built yet -> fall back to the live query
    rows = live_heatmap(min_lat, max_lat, min_lon, max_lon, cell_size, event_type, year, dedupe)
    return {"count": len(rows), "cell_size": cell_size, "data": rows}

def live_heatmap(min_lat, max_lat, min_lon, max_lon, cell_size, event_type, year,
                 dedupe, inner_box=None):
    """Count events per grid cell straight from the events table.

    This reads many rows (all of Vilnius is ~430k), so instead of the R-tree
    (which then has to jump into the big events table once per row) we filter
    on latitude/longitude directly. The idx_geo_cover index stores latitude,
    longitude, type, year and cluster_id together, so SQLite scans one slice of
    that index and never touches the table.
    (The R-tree is still the better choice for /events, which stops at LIMIT.)

    inner_box=(lat1, lat2, lon1, lon2): if given, skip points inside it and only
    count the strip along the edges of the map box (used by cached_heatmap)."""
    sql = f"""
        SELECT
            ROUND(e.latitude / ?, 0) * ? AS cell_lat,
            ROUND(e.longitude / ?, 0) * ? AS cell_lon,
            {count_expr(dedupe)} AS count
        FROM events e
        WHERE e.latitude BETWEEN ? AND ?
        AND e.longitude BETWEEN ? AND ?
    """
    params = [cell_size, cell_size, cell_size, cell_size, min_lat, max_lat, min_lon, max_lon]

    if inner_box is not None:
        sql += " AND (e.latitude < ? OR e.latitude > ? OR e.longitude < ? OR e.longitude > ?)"
        params.extend(inner_box)

    if event_type is not None:
        sql += " AND higher_level_incident_type = ?"
        params.append(event_type)

    if year is not None:
        sql += " AND year = ?"
        params.append(year)

    sql += " GROUP BY cell_lat, cell_lon"
    return query_db(sql, tuple(params))

def cached_heatmap(min_lat, max_lat, min_lon, max_lon, cell_size, event_type, year, dedupe):
    """Same result as live_heatmap, but read from the precomputed heat_cells table.

    Each stored cell knows the extent (min/max lat/lon) of its points:
    - cell completely inside the map box -> the stored count is exactly right.
    - cell cut by the box edge -> some of its points are outside the box, so
      those few cells are counted live (only the thin strip along the edges).
    Cells that are completely outside the box are skipped by the WHERE."""
    # cell_lat_idx * ? gives the very same float as ROUND(lat / ?, 0) * ? in the
    # live query, so cell_lat/cell_lon in the JSON stay identical.
    sql = f"""
        SELECT cell_lat_idx * ? AS cell_lat, cell_lon_idx * ? AS cell_lon,
               {"incidents" if dedupe else "calls"} AS count,
               min_lat, max_lat, min_lon, max_lon
        FROM heat_cells
        WHERE cell_size = ? AND event_type = ? AND year = ?
        AND cell_lat_idx BETWEEN ? AND ?
        AND max_lat >= ? AND min_lat <= ? AND max_lon >= ? AND min_lon <= ?
    """
    params = (
        cell_size, cell_size, cell_size,
        "__all__" if event_type is None else event_type,  # "__all__" = no type filter
        0 if year is None else year,                       # 0 = no year filter
        # rough row range (+-1 cell of slack) so SQLite reads only the needed
        # part of the primary key; the extent checks below are the exact test
        math.floor(min_lat / cell_size) - 1, math.ceil(max_lat / cell_size) + 1,
        min_lat, max_lat, min_lon, max_lon,
    )
    result = []
    edge_cells = set()
    for c in query_db(sql, params):
        inside = (c["min_lat"] >= min_lat and c["max_lat"] <= max_lat
                  and c["min_lon"] >= min_lon and c["max_lon"] <= max_lon)
        if inside:
            result.append({"cell_lat": c["cell_lat"], "cell_lon": c["cell_lon"], "count": c["count"]})
        else:
            edge_cells.add((c["cell_lat"], c["cell_lon"]))

    if edge_cells:
        # A cell is at most 1 cell_size wide, so all in-box points of a cell
        # cut by the edge lie within 1 cell_size of that edge. (1.01 adds a
        # little slack for float rounding.) Points further inside are skipped.
        m = 1.01 * cell_size
        inner_box = (min_lat + m, max_lat - m, min_lon + m, max_lon - m)
        for r in live_heatmap(min_lat, max_lat, min_lon, max_lon, cell_size,
                              event_type, year, dedupe, inner_box):
            if (r["cell_lat"], r["cell_lon"]) in edge_cells:
                result.append(r)

    # Same order as the live query's GROUP BY
    result.sort(key=lambda r: (r["cell_lat"], r["cell_lon"]))
    return result

@app.get("/events")
def get_events(
    #Return events inside a geographic bounding box, with optional filters."""
    min_lat: float = Query(..., description="South edge of the map"),
    max_lat: float = Query(..., description="North edge of the map"),
    min_lon: float = Query(..., description="West edge of the map"),
    max_lon: float = Query(..., description="East edge of the map"),
    event_type: str = Query(None, description="Filter by higher-level incident type"),
    year: int = Query(None, description="Filter by year"),
    limit: int = Query(2000, description="Max events to reuturn"),
    dedupe: bool = Query(False, description="One pin per unique incident instead of one per call"),
    #The things after ? in the URL are called query parameters, and FastAPI makes it easy to define and validate them using the Query class.
    #The ... means it's required, and the description is used in the API docs."""
    #URL request parameter example: /events?min_lat=53.8&max_lat=56&min_lon=20&max_lon=26&event_type=Fire&year=2020&limit=100
):
    """Return events inside a geographic bounding box, with optional filters.
    calls = how many calls this pin stands for (always 1 unless dedupe=true)."""
    sql = f"""
        SELECT e.latitude, e.longitude, e.higher_level_incident_type, e.lower_level_incident_type,
            e.year, e.month, e.data_quality_flag, e.object_id, e.cluster_id,
            {CALLS_IN_CLUSTER if dedupe else "1"} AS calls
        FROM events_rtree r
        JOIN events e ON e.rowid = r.id
        WHERE r.min_lat >= ? AND r.max_lat <= ?
        AND r.min_lon >= ? AND r.max_lon <= ?
    """
    params = [min_lat, max_lat, min_lon, max_lon]

    # (leading space matters: without it the SQL would read "...<= ?AND ...")
    if event_type is not None:
        sql += " AND higher_level_incident_type = ?"
        params.append(event_type)

    if year is not None:
        sql += " AND year = ?"
        params.append(year)

    if dedupe:
        # One pin per incident: keep only the first call of each cluster.
        # (No GROUP BY, so SQLite can stop as soon as it reaches LIMIT.)
        sql += f" AND e.cluster_id IS NOT NULL AND {FIRST_CALL_OF_CLUSTER}"

    # Ask for one extra row: if it comes back, there are more events than
    # `limit`, so the frontend can say "showing first N, zoom in for more".
    sql += " LIMIT ?"
    params.append(limit + 1)

    rows = query_db(sql, tuple(params))
    truncated = len(rows) > limit
    rows = rows[:limit]  # drop the extra row again
    return {"count": len(rows), "truncated": truncated, "data": rows}

@app.get("/predict")
def predict(lat: float, lon: float, month: int, year: int):
    """
    Predict the top-3 most likely incident types at a given location and time.
    Returns: {"data": [{"type": "...", "probability": 0.xx}, ...]}
    """
    import numpy as np

    # Build a single-row feature array matching v1's training features
    X = [[lat, lon, month, year]]

    # predict_proba returns shape (1, n_classes)
    probabilities = predictor.predict_proba(X)[0]

    # Get top 3 indices, highest to lowest
    top3_indices = np.argsort(probabilities)[::-1][:3]

    # Map to class names + probabilities
    top3 = [
        {
            "type": predictor_classes[i],
            "probability": float(probabilities[i])
        }
        for i in top3_indices
    ]

    return {"data": top3}

@app.get("/historical-near-point")
def historical_near_point(lat: float, lon: float, radius_m: float = 500):
    """
    Return counts of incident types within `radius_m` of (lat, lon),
    using the R-Tree for fast spatial lookup.
    """
    # Convert radius in meters to degrees (approximate, fine at Lithuania latitude)
    # 1 degree latitude ≈ 111 km. 1 degree longitude at 55°N ≈ 64 km.
    lat_delta = radius_m / 111_000
    lon_delta = radius_m / 64_000

    sql = """
        SELECT e.lower_level_incident_type AS type, COUNT(*) AS count
        FROM events_rtree r
        JOIN events e ON e.rowid = r.id
        WHERE r.min_lat >= ? AND r.max_lat <= ?
          AND r.min_lon >= ? AND r.max_lon <= ?
        GROUP BY e.lower_level_incident_type
        ORDER BY count DESC
        LIMIT 3
    """
    params = (
        lat - lat_delta, lat + lat_delta,
        lon - lon_delta, lon + lon_delta,
    )
    rows = query_db(sql, params)

    # Also get the total count for context
    total_sql = """
        SELECT COUNT(*) as total
        FROM events_rtree r
        WHERE r.min_lat >= ? AND r.max_lat <= ?
          AND r.min_lon >= ? AND r.max_lon <= ?
    """
    total_row = query_db(total_sql, params)
    total = total_row[0]['total'] if total_row else 0

    return {"data": rows, "total": total, "radius_m": radius_m}

# /danger-zones now lives in danger.py (see the include_router lines at the top).

# ===== Analytics charts =====
# These three endpoints have no filters except dedupe, and the data never
# changes while the server runs, so each answer is computed once (~0.5-2 s,
# they read all ~1.8M 'ok' rows) and then kept in memory by @lru_cache.
# Restart the server after rebuilding events.db.

@app.get("/stats/by-month")
def stats_by_month(dedupe: bool = Query(False, description="Count unique incidents (clusters) instead of calls")):
    """Returns total event count per (year, month) for the time series chart."""
    return {"data": by_month_rows(dedupe)}

@lru_cache
def by_month_rows(dedupe):
    sql = f"""
        SELECT year, month, {count_expr(dedupe)} as count
        FROM events e
        WHERE data_quality_flag = 'ok'
        GROUP BY year, month
        ORDER BY year, month
    """
    rows = query_db(sql)
    # Add a 'period' string for chart label (e.g. '2022-03')
    for row in rows:
        row['period'] = f"{row['year']}-{row['month']:02d}"
    return rows


@app.get("/stats/by-higher-type")
def stats_by_higher_type(dedupe: bool = Query(False, description="Count unique incidents (clusters) instead of calls")):
    """Returns event count per higher-level type (15 categories)."""
    return {"data": by_higher_type_rows(dedupe)}

@lru_cache
def by_higher_type_rows(dedupe):
    sql = f"""
        SELECT higher_level_incident_type as type, {count_expr(dedupe)} as count
        FROM events e
        WHERE data_quality_flag = 'ok'
        GROUP BY higher_level_incident_type
        ORDER BY count DESC, type
    """
    return query_db(sql)


@app.get("/stats/by-year-and-type")
def stats_by_year_and_type(dedupe: bool = Query(False, description="Count unique incidents (clusters) instead of calls")):
    """Returns counts of top 5 higher-level types broken down by year (for the year-over-year chart)."""
    pivoted, top_types = by_year_and_type_rows(dedupe)
    return {"data": pivoted, "types": top_types}

@lru_cache
def by_year_and_type_rows(dedupe):
    # First get the top 5 types overall (same numbers as /stats/by-higher-type,
    # so reuse its cached answer instead of scanning the table again)
    top_types = [r['type'] for r in by_higher_type_rows(dedupe)[:5]]

    # Then for each year, count events per top type
    placeholders = ','.join(['?'] * len(top_types))
    sql = f"""
        SELECT year, higher_level_incident_type as type, {count_expr(dedupe)} as count
        FROM events e
        WHERE data_quality_flag = 'ok'
          AND higher_level_incident_type IN ({placeholders})
        GROUP BY year, higher_level_incident_type
        ORDER BY year, type
    """
    rows = query_db(sql, tuple(top_types))

    # Pivot the data so each row is one year with all types as columns (recharts likes this shape)
    years = sorted(set(r['year'] for r in rows))
    pivoted = []
    for year in years:
        row = {'year': str(year)}
        for t in top_types:
            count = next((r['count'] for r in rows if r['year'] == year and r['type'] == t), 0)
            row[t] = count
        pivoted.append(row)

    return pivoted, top_types

@app.get("/region-stats")
def region_stats(city: str):
    """Returns pre-computed stats for one of the named cities."""
    if city not in city_stats_cache:
        return {"error": f"Unknown city: {city}"}
    return city_stats_cache[city]
