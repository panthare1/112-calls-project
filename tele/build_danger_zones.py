"""Build the "danger zone" table (tele/danger.db) from events.db.

Run once (and again whenever events.db changes):
    myenv/Scripts/python.exe build_danger_zones.py

WHAT IT COMPUTES
1. Lithuania is split into a grid of ~500 m cells (sizes below).
2. For every cell and every higher_level_incident_type (plus an "ALL" row that
   ignores the type), we count UNIQUE incidents = COUNT(DISTINCT cluster_id).
   Several calls about the same incident share one cluster_id, so counting rows
   would make one car crash with 10 callers look like 10 crashes.
   Rows with NULL cluster_id (training, admin, operator-marked duplicates) are
   skipped. See README_CLUSTERING.md.
3. per_month = incidents / months_covered, where months_covered is the number
   of distinct (year, month) pairs in the data (computed, not hard-coded).
4. percentile = how unusual the cell is compared with the other cells of the
   SAME type: the share of cells (with at least 1 incident of that type) whose
   per-month rate is <= this cell's rate, on a 0-100 scale.
5. level = "high" if percentile >= 99, "elevated" if >= 95, AND the cell has at
   least MIN_INCIDENTS unique incidents. Other cells are not stored.

IMPORTANT CAVEAT
We have no population (or visitor) data, so this measures where incidents
CONCENTRATE, not how risky a place is per person. City centres, hospitals,
train/bus stations, prisons and shopping centres will dominate simply because
many people are there (or because calls get geocoded to them).
"""
import sqlite3
import time
from pathlib import Path

# ---- Settings (change here, then re-run) -----------------------------------
# Cell size in degrees. At 55 deg N: 0.005 deg lat ~ 556 m, 0.008 deg lon ~ 510 m,
# so the cells are roughly square, about 500 m across.
CELL_LAT_SIZE = 0.005
CELL_LON_SIZE = 0.008

HIGH_PERCENTILE = 99.0       # top 1% of cells of that type -> "high"
ELEVATED_PERCENTILE = 95.0   # top 5% of cells of that type -> "elevated"
MIN_INCIDENTS = 10           # a cell needs at least this many unique incidents
                             # in total, so 2 incidents of a rare type can't be "high"

ALL_TYPES = "ALL"            # event_type value used for the "every type" rows

HERE = Path(__file__).resolve().parent   # paths relative to this file, not the cwd
EVENTS_DB = HERE / "events.db"
DANGER_DB = HERE / "danger.db"


def open_events_db():
    """Open events.db read-only (other programs may be using it at the same time)."""
    conn = sqlite3.connect(f"file:{EVENTS_DB.as_posix()}?mode=ro", uri=True)
    conn.execute("PRAGMA busy_timeout = 10000")  # wait up to 10 s if the file is locked
    return conn


def count_months_covered(conn):
    """Number of distinct (year, month) pairs that have usable incidents."""
    sql = """SELECT COUNT(*) FROM (
                 SELECT DISTINCT year, month FROM events WHERE cluster_id IS NOT NULL)"""
    return conn.execute(sql).fetchone()[0]


def count_per_cell(conn):
    """Unique incidents per (type, cell), plus the ALL rows. Returns a DataFrame.

    The cell number is ROUND(lat / size), so cell_lat = number * size is the
    cell CENTRE (same idea as the /heatmap endpoint). Note: an incident whose
    calls fall on both sides of a cell border is counted once in each cell."""
    cell_cols = f"""CAST(ROUND(latitude / {CELL_LAT_SIZE}) AS INTEGER) AS lat_idx,
                    CAST(ROUND(longitude / {CELL_LON_SIZE}) AS INTEGER) AS lon_idx"""
    where = "WHERE cluster_id IS NOT NULL AND latitude IS NOT NULL AND longitude IS NOT NULL"

    by_type_sql = f"""
        SELECT higher_level_incident_type AS event_type, {cell_cols},
               COUNT(DISTINCT cluster_id) AS incidents
        FROM events {where}
        GROUP BY event_type, lat_idx, lon_idx"""
    # ALL is its own query (not a sum of the types) so that an incident whose
    # calls were filed under two types is still counted only once.
    all_sql = f"""
        SELECT '{ALL_TYPES}' AS event_type, {cell_cols},
               COUNT(DISTINCT cluster_id) AS incidents
        FROM events {where}
        GROUP BY lat_idx, lon_idx"""

    # pandas is imported here (not at the top) so that danger.py can import the
    # constants from this file without loading pandas into the web server.
    import pandas as pd
    by_type = pd.read_sql_query(by_type_sql, conn)
    all_rows = pd.read_sql_query(all_sql, conn)
    return pd.concat([by_type, all_rows], ignore_index=True)


def score_cells(cells, months_covered):
    """Add per_month, percentile and level columns; keep only flagged cells."""
    cells = cells[cells["event_type"].notna()].copy()
    cells["per_month"] = cells["incidents"] / months_covered

    # Percentile rank inside each type. method="max": tied cells all get the
    # rank of the last one, so the value reads "share of cells <= this one".
    # Only cells with >= 1 incident exist in the table, as the definition asks.
    cells["percentile"] = (
        cells.groupby("event_type")["per_month"].rank(pct=True, method="max") * 100
    )

    cells["level"] = None
    big_enough = cells["incidents"] >= MIN_INCIDENTS
    cells.loc[big_enough & (cells["percentile"] >= ELEVATED_PERCENTILE), "level"] = "elevated"
    cells.loc[big_enough & (cells["percentile"] >= HIGH_PERCENTILE), "level"] = "high"

    flagged = cells[cells["level"].notna()].copy()
    # Turn cell numbers back into centre coordinates (rounded to hide float noise).
    flagged["cell_lat"] = (flagged["lat_idx"] * CELL_LAT_SIZE).round(6)
    flagged["cell_lon"] = (flagged["lon_idx"] * CELL_LON_SIZE).round(6)
    flagged["per_month"] = flagged["per_month"].round(3)
    flagged["percentile"] = flagged["percentile"].round(2)
    return flagged[["event_type", "cell_lat", "cell_lon", "incidents",
                    "per_month", "percentile", "level"]]


def write_danger_db(flagged, months_covered):
    """(Re)create danger_cells and a small meta table in danger.db."""
    conn = sqlite3.connect(DANGER_DB)
    conn.execute("DROP TABLE IF EXISTS danger_cells")
    conn.execute("""CREATE TABLE danger_cells (
                        event_type TEXT NOT NULL,
                        cell_lat REAL NOT NULL,
                        cell_lon REAL NOT NULL,
                        incidents INTEGER NOT NULL,
                        per_month REAL NOT NULL,
                        percentile REAL NOT NULL,
                        level TEXT NOT NULL)""")
    conn.executemany("INSERT INTO danger_cells VALUES (?, ?, ?, ?, ?, ?, ?)",
                     flagged.itertuples(index=False, name=None))
    # The API always filters by type + a lat/lon box, so this index makes it fast.
    conn.execute("CREATE INDEX idx_danger ON danger_cells(event_type, cell_lat, cell_lon)")

    # Small key/value table so the API (or a curious person) can see how it was built.
    conn.execute("DROP TABLE IF EXISTS meta")
    conn.execute("CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT)")
    conn.executemany("INSERT INTO meta VALUES (?, ?)", [
        ("cell_lat_size", str(CELL_LAT_SIZE)),
        ("cell_lon_size", str(CELL_LON_SIZE)),
        ("months_covered", str(months_covered)),
        ("high_percentile", str(HIGH_PERCENTILE)),
        ("elevated_percentile", str(ELEVATED_PERCENTILE)),
        ("min_incidents", str(MIN_INCIDENTS)),
        ("built_at", time.strftime("%Y-%m-%d %H:%M:%S")),
    ])
    conn.commit()
    conn.close()


def print_summary(flagged, months_covered):
    print(f"\nMonths covered: {months_covered}")
    print("Flagged cells per type:")
    counts = flagged.pivot_table(index="event_type", columns="level",
                                 values="incidents", aggfunc="count", fill_value=0)
    print(counts.to_string())
    print(f"\nTop 5 '{ALL_TYPES}' cells:")
    top = flagged[flagged["event_type"] == ALL_TYPES].nlargest(5, "incidents")
    print(top.to_string(index=False))


def main():
    start = time.time()
    conn = open_events_db()
    months_covered = count_months_covered(conn)
    print("Counting unique incidents per cell (this reads ~2M rows)...")
    cells = count_per_cell(conn)
    conn.close()
    print(f"  {len(cells)} (type, cell) pairs with >= 1 incident")

    flagged = score_cells(cells, months_covered)
    write_danger_db(flagged, months_covered)
    print_summary(flagged, months_covered)
    print(f"\nWrote {len(flagged)} rows to {DANGER_DB} in {time.time() - start:.1f}s")


if __name__ == "__main__":
    main()
