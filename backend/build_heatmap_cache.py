"""
Builds the `heat_cells` table in events.db: precomputed heatmap counts.

Why: /heatmap for the whole country has to group ~2M rows every time
(~3-8 s). The map only offers three cell sizes, so we count every grid cell
once here and the API just reads the answers (well under 1 s).

Run it AFTER build_db.py, add_rtree.py and inject_clusters.py (it needs the
cluster_id column and the idx_geo_cover index). Safe to re-run: the table is
replaced in one short transaction.

One row per (cell_size, event_type, year, grid cell):
  cell_lat_idx / cell_lon_idx  ROUND(lat / size, 0), the same number the live
                               query computes, so idx * size gives the
                               identical cell_lat / cell_lon float.
  calls                        COUNT(*)                  (dedupe=false)
  incidents                    COUNT(DISTINCT cluster_id) (dedupe=true)
  min_lat ... max_lon          the extent of the points in this cell. The API
                               uses them to see if a cell lies completely
                               inside the requested map box (then the stored
                               count is exact) or is cut by the box edge (then
                               it counts that cell live).
"ALL" rows: event_type = '__all__' and/or year = 0 mean "no filter".
They are counted separately (not summed), because COUNT(DISTINCT cluster_id)
can't be added up: one incident can contain calls of two types or years.
"""

from pathlib import Path
import sqlite3
import time

# Must be exactly the floats the frontend sends (server.py checks with ==).
CELL_SIZES = (0.01, 0.05, 0.1)
ALL_TYPES = '__all__'
ALL_YEARS = 0


def compute_rows(conn):
    """Read-only part: run the GROUP BY queries and return all rows as a list.
    Done before opening the write transaction, so other programs reading the
    db are never blocked while we crunch numbers."""
    rows = []
    # The four filter combinations the API can ask for.
    combos = [
        (f"'{ALL_TYPES}'", str(ALL_YEARS)),          # no filters
        ("higher_level_incident_type", str(ALL_YEARS)),  # type only
        (f"'{ALL_TYPES}'", "year"),                  # year only
        ("higher_level_incident_type", "year"),      # type and year
    ]
    for size in CELL_SIZES:
        for type_expr, year_expr in combos:
            t = time.time()
            # INDEXED BY idx_geo_cover: that index holds every column we need,
            # so SQLite scans it instead of jumping into the big table 2M times.
            # Rows with NULL type/year are left out of the per-type/per-year
            # rows, because the API can't filter on NULL anyway.
            sql = f"""
                SELECT ? AS cell_size,
                       {type_expr} AS t, {year_expr} AS y,
                       ROUND(latitude / ?, 0) AS li,
                       ROUND(longitude / ?, 0) AS lo,
                       COUNT(*), COUNT(DISTINCT cluster_id),
                       MIN(latitude), MAX(latitude), MIN(longitude), MAX(longitude)
                FROM events INDEXED BY idx_geo_cover
                WHERE latitude IS NOT NULL AND longitude IS NOT NULL
                  AND t IS NOT NULL AND y IS NOT NULL
                GROUP BY t, y, li, lo
            """
            part = conn.execute(sql, (size, size, size)).fetchall()
            rows.extend(part)
            print(f"  size {size}, type={type_expr[:10]}, year={year_expr}: "
                  f"{len(part):,} cells in {time.time() - t:.1f}s")
    return rows


def write_rows(conn, rows):
    """Write part: replace the table in one quick transaction."""
    # Big cache so the transaction stays in memory and only locks the file
    # for the final commit (readers keep working meanwhile).
    conn.execute("PRAGMA cache_size = -300000")
    conn.execute("BEGIN IMMEDIATE")
    conn.execute("DROP TABLE IF EXISTS heat_cells")
    # WITHOUT ROWID + this primary key: rows are stored sorted by
    # (size, type, year, cell_lat_idx), so the API reads one compact slice.
    conn.execute("""
        CREATE TABLE heat_cells (
            cell_size REAL NOT NULL,
            event_type TEXT NOT NULL,
            year INTEGER NOT NULL,
            cell_lat_idx REAL NOT NULL,
            cell_lon_idx REAL NOT NULL,
            calls INTEGER NOT NULL,
            incidents INTEGER NOT NULL,
            min_lat REAL, max_lat REAL, min_lon REAL, max_lon REAL,
            PRIMARY KEY (cell_size, event_type, year, cell_lat_idx, cell_lon_idx)
        ) WITHOUT ROWID
    """)
    conn.executemany("INSERT INTO heat_cells VALUES (?,?,?,?,?,?,?,?,?,?,?)", rows)
    conn.commit()


def main():
    db_path = Path(__file__).parent / 'events.db'
    # timeout=60: if another program is busy with the db, wait instead of failing.
    conn = sqlite3.connect(db_path, timeout=60)
    conn.execute("PRAGMA busy_timeout = 60000")

    print("Counting heatmap cells...")
    t = time.time()
    rows = compute_rows(conn)
    print(f"  {len(rows):,} rows computed in {time.time() - t:.1f}s")

    print("Writing heat_cells table...")
    t = time.time()
    write_rows(conn, rows)
    print(f"  written in {time.time() - t:.1f}s")
    conn.close()
    print("Done.")


if __name__ == '__main__':
    main()
