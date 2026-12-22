"""/danger-zones endpoint: serves the cells precomputed by build_danger_zones.py.

Plug it into server.py with:
    from danger import router as danger_router
    app.include_router(danger_router)

What a "danger zone" is (details in build_danger_zones.py): a ~500 m cell whose
unique-incidents-per-month rate is in the top 5% ("elevated") or top 1% ("high")
of all cells for that incident type, with at least 10 unique incidents.
Caveat: without population data this shows where incidents CONCENTRATE
(city centres, hospitals, stations...), not per-person risk.
"""
import sqlite3
from pathlib import Path
from typing import Literal, Optional

from fastapi import APIRouter, HTTPException, Query

from build_danger_zones import ALL_TYPES, CELL_LAT_SIZE, CELL_LON_SIZE

router = APIRouter()

# Path relative to this file, so it works no matter which folder uvicorn starts in.
DANGER_DB = Path(__file__).resolve().parent / "danger.db"


def query_danger_db(sql, params=()):
    """Run a read-only query on danger.db and return rows as a list of dicts."""
    if not DANGER_DB.exists():
        # 503 = "service unavailable": the data simply hasn't been built yet.
        raise HTTPException(
            status_code=503,
            detail="danger.db not found. Run: python build_danger_zones.py (in the tele folder)",
        )
    conn = sqlite3.connect(f"file:{DANGER_DB.as_posix()}?mode=ro", uri=True)
    conn.execute("PRAGMA busy_timeout = 10000")  # wait if the build script is writing
    conn.row_factory = sqlite3.Row
    try:
        return [dict(row) for row in conn.execute(sql, params).fetchall()]
    finally:
        conn.close()


@router.get("/danger-zones")
def danger_zones(
    min_lat: float = Query(..., description="South edge of the map"),
    max_lat: float = Query(..., description="North edge of the map"),
    min_lon: float = Query(..., description="West edge of the map"),
    max_lon: float = Query(..., description="East edge of the map"),
    event_type: Optional[str] = Query(None, description="higher_level_incident_type; empty = ALL"),
    level: Optional[Literal["high", "elevated"]] = Query(None, description="Only this level; empty = both"),
):
    """Danger cells inside the map box. cell_lat/cell_lon are cell CENTRES;
    draw each cell as centre +/- half of cell_lat_size / cell_lon_size."""
    # Expand the box by half a cell so cells that only partly overlap the
    # visible map are still returned (their centre may be just outside).
    sql = """
        SELECT cell_lat, cell_lon, incidents, per_month, percentile, level
        FROM danger_cells
        WHERE event_type = ?
          AND cell_lat BETWEEN ? AND ?
          AND cell_lon BETWEEN ? AND ?
    """
    params = [
        event_type or ALL_TYPES,   # None or "" -> ALL
        min_lat - CELL_LAT_SIZE / 2, max_lat + CELL_LAT_SIZE / 2,
        min_lon - CELL_LON_SIZE / 2, max_lon + CELL_LON_SIZE / 2,
    ]
    if level is not None:
        sql += " AND level = ?"
        params.append(level)
    sql += " ORDER BY percentile DESC, incidents DESC"

    rows = query_danger_db(sql, tuple(params))
    return {"cell_lat_size": CELL_LAT_SIZE, "cell_lon_size": CELL_LON_SIZE, "data": rows}
