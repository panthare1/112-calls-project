"""Forecast API: expected unique incidents per month, nationally or for a map box.

Plug into server.py with:
    from forecast import router as forecast_router
    app.include_router(forecast_router)

All the heavy work (history, backtest, forecast) is done once by
build_forecast.py, which writes forecast.db. This file only reads it.

Not the same as /predict in server.py: /predict uses the ML model to guess
which incident TYPE is likely at a map point; /forecast predicts HOW MANY
unique incidents to expect per month.
"""
import sqlite3
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query

router = APIRouter()

# Next to this file, so it works no matter which folder the server starts in.
FORECAST_DB = Path(__file__).parent / "forecast.db"


def query_forecast(sql, params=()):
    """Run a read-only query on forecast.db and return a list of dicts."""
    if not FORECAST_DB.exists():
        # 503 = "service unavailable": the server is fine, the data isn't built yet.
        raise HTTPException(
            status_code=503,
            detail="Forecast data not built yet. Run: python build_forecast.py (in the backend folder).",
        )
    conn = sqlite3.connect(f"file:{FORECAST_DB.as_posix()}?mode=ro", uri=True)
    conn.execute("PRAGMA busy_timeout = 10000")
    conn.execute("PRAGMA mmap_size = 200000000")  # the file is ~80 MB, read it from memory
    conn.row_factory = sqlite3.Row
    rows = [dict(r) for r in conn.execute(sql, params).fetchall()]
    conn.close()
    return rows


def area_monthly_counts(event_type, min_lat, max_lat, min_lon, max_lon):
    """Unique incidents per month inside the box: {(year, month): incidents}.

    The `incidents` table already has one entry per unique incident (with a
    count n for incidents at the exact same spot), so we just add up n.
    For "ALL" we only add rows with is_first=1, so an incident whose calls were
    labelled with two different types is still counted once.
    latitude/longitude BETWEEN lets SQLite read just one slice of the table."""
    sql = """
        SELECT year, month, SUM(n) AS incidents
        FROM incidents
        WHERE latitude BETWEEN ? AND ? AND longitude BETWEEN ? AND ?
    """
    params = [min_lat, max_lat, min_lon, max_lon]
    if event_type == "ALL":
        sql += " AND is_first = 1"
    else:
        sql += " AND event_type = ?"
        params.append(event_type)
    sql += " GROUP BY year, month"
    return {(r["year"], r["month"]): r["incidents"] for r in query_forecast(sql, tuple(params))}


@router.get("/forecast")
def forecast(
    event_type: str = Query("ALL", description="Higher-level incident type, or ALL"),
    min_lat: float = Query(None, description="South edge of the area (optional)"),
    max_lat: float = Query(None, description="North edge of the area (optional)"),
    min_lon: float = Query(None, description="West edge of the area (optional)"),
    max_lon: float = Query(None, description="East edge of the area (optional)"),
):
    """Monthly history + 6-month forecast of unique incidents.
    Without a box: all of Lithuania. With all four box edges: that area only."""
    box = [min_lat, max_lat, min_lon, max_lon]
    if any(v is not None for v in box) and any(v is None for v in box):
        raise HTTPException(status_code=400,
                            detail="Give all four of min_lat, max_lat, min_lon, max_lon, or none.")
    is_area = box[0] is not None

    chosen = query_forecast("SELECT method, mape FROM chosen_method WHERE event_type = ?",
                           (event_type,))
    if not chosen:
        raise HTTPException(status_code=404, detail=f"No forecast for event_type '{event_type}'.")

    # Only complete months: partial months (data started/stopped mid-month)
    # would look like a sudden drop in incidents, which never really happened.
    national = query_forecast(
        """SELECT year, month, incidents FROM monthly_history
           WHERE event_type = ? AND complete = 1 ORDER BY year, month""", (event_type,))
    future = query_forecast(
        """SELECT year, month, expected, low, high, method FROM forecast
           WHERE event_type = ? ORDER BY year, month""", (event_type,))
    meta = {r["key"]: r["value"] for r in query_forecast("SELECT key, value FROM meta")}

    result = {
        "event_type": event_type,
        "scope": "national",
        "method": chosen[0]["method"],
        "backtest_mape": round(chosen[0]["mape"], 1),
        "excluded_months": meta.get("excluded_months", ""),
        "history": national,
        "forecast": future,
    }
    # A box that contains every incident (zoomed far out) IS the national
    # answer, so skip the slow area query and the share would be 1.0 anyway.
    if is_area and "min_lat" in meta and (
            min_lat <= float(meta["min_lat"]) and max_lat >= float(meta["max_lat"])
            and min_lon <= float(meta["min_lon"]) and max_lon >= float(meta["max_lon"])):
        is_area = False
    result["scope"] = "area" if is_area else "national"
    if not is_area:
        return result

    # ---- area: scale the national forecast by the area's share ----
    # ASSUMPTION (keep it simple and honest): the area's share of national
    # incidents of this type stays the same in the future as it was over the
    # whole history. E.g. if Vilnius had 25% of all fires so far, we expect 25%
    # of next month's national fires there. This ignores local trends, but with
    # only ~2 years of monthly data per small area, a local model would mostly
    # be fitting noise.
    counts = area_monthly_counts(event_type, *box)
    area_history = [{"year": r["year"], "month": r["month"],
                     "incidents": counts.get((r["year"], r["month"]), 0)}
                    for r in national]
    national_total = sum(r["incidents"] for r in national)
    area_total = sum(r["incidents"] for r in area_history)
    share = area_total / national_total if national_total else 0.0

    result["share"] = round(share, 4)
    result["history"] = area_history
    result["forecast"] = [
        {"year": f["year"], "month": f["month"], "method": f["method"],
         "expected": round(f["expected"] * share),
         "low": round(f["low"] * share),
         "high": round(f["high"] * share)}
        for f in future
    ]
    return result
