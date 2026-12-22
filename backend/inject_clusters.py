"""
Fast injection: writes cluster_id from events_clustered.csv into events.db.
Uses bulk operations instead of per-row UPDATE.
Afterwards it creates the "covering" indexes server.py relies on and runs ANALYZE.
Next step after this: build_heatmap_cache.py (see README_v2.md for the full order).
"""

from pathlib import Path
import sqlite3
import pandas as pd
import time


def main():
    script_dir = Path(__file__).parent
    db_path = script_dir / 'events.db'
    csv_path = script_dir / 'events_clustered.csv'

    print(f"Reading {csv_path}...")
    df = pd.read_csv(csv_path, encoding='utf-8')
    print(f"  {len(df):,} rows loaded")

    # Keep only the columns we need for the join
    cluster_df = df[['incident_id', 'cluster_id']].copy()
    print(f"  {cluster_df['cluster_id'].notna().sum():,} rows have a cluster_id")

    print(f"\nConnecting to {db_path}...")
    # timeout=60: wait instead of failing if the API is reading the db right now
    conn = sqlite3.connect(db_path, timeout=60)
    cur = conn.cursor()

    # Drop every index that contains cluster_id (will rebuild at end).
    # Otherwise SQLite would have to update all of them for each of the ~2M
    # changed rows, which makes the UPDATE much slower.
    print("  Dropping indexes that contain cluster_id (will rebuild at end)...")
    for name in ("idx_cluster", "idx_type_cluster", "idx_year_type_cluster", "idx_geo_cover"):
        cur.execute(f"DROP INDEX IF EXISTS {name}")
    conn.commit()

    # Verify cluster_id column exists (it should from the previous attempt)
    existing_cols = [row[1] for row in cur.execute("PRAGMA table_info(events)").fetchall()]
    if 'cluster_id' not in existing_cols:
        print("  Adding cluster_id column...")
        cur.execute("ALTER TABLE events ADD COLUMN cluster_id TEXT")
        conn.commit()

    # Step 1: Bulk-write the (incident_id, cluster_id) pairs to a temp table
    print("\nStep 1/3: Bulk-writing cluster_id mapping to temp table...")
    t = time.time()
    cluster_df.to_sql('_cluster_map', conn, if_exists='replace', index=False)
    print(f"  Done in {time.time() - t:.1f}s")

    # Step 2: Index the temp table on incident_id for the join.
    # IMPORTANT: without this index every one of the ~2M rows would scan the
    # whole temp table to find its incident_id, and the script would
    # effectively never finish. With it, each lookup is instant.
    print("\nStep 2/3: Indexing temp table and updating events...")
    t = time.time()
    cur.execute("CREATE INDEX IF NOT EXISTS _cluster_map_idx ON _cluster_map(incident_id)")
    conn.commit()

    # Bulk UPDATE using the join
    cur.execute("""
        UPDATE events
        SET cluster_id = (
            SELECT cluster_id FROM _cluster_map WHERE _cluster_map.incident_id = events.incident_id
        )
    """)
    conn.commit()
    print(f"  Done in {time.time() - t:.1f}s")

    # Step 3: Clean up the temp table and rebuild the final index
    print("\nStep 3/3: Cleaning up and indexing cluster_id...")
    t = time.time()
    cur.execute("DROP TABLE _cluster_map")
    cur.execute("CREATE INDEX idx_cluster ON events(cluster_id)")
    conn.commit()
    print(f"  Done in {time.time() - t:.1f}s")

    # "Covering" indexes for the API (server.py). Each one contains every column
    # its query needs, so SQLite can answer from the small index alone instead of
    # reading the big table. Created AFTER the UPDATE so the update isn't slowed
    # down by keeping them in sync row by row.
    print("\nEnsuring covering indexes for the API...")
    t = time.time()
    # /stats/by-type?dedupe=true (no year filter)
    cur.execute("CREATE INDEX IF NOT EXISTS idx_type_cluster "
                "ON events(higher_level_incident_type, cluster_id)")
    # /stats/by-type?dedupe=true&year=...
    cur.execute("CREATE INDEX IF NOT EXISTS idx_year_type_cluster "
                "ON events(year, higher_level_incident_type, cluster_id)")
    # /heatmap (live part) and build_heatmap_cache.py: scan a latitude range,
    # everything else is read from the index
    cur.execute("CREATE INDEX IF NOT EXISTS idx_geo_cover "
                "ON events(latitude, longitude, higher_level_incident_type, year, cluster_id)")
    conn.commit()

    # ANALYZE saves statistics about the indexes so SQLite's query planner
    # can pick the best one for each query.
    print("  Running ANALYZE...")
    cur.execute("ANALYZE")
    conn.commit()
    print(f"  Done in {time.time() - t:.1f}s")

    # Verify
    print("\nVerifying...")
    total = cur.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    clustered = cur.execute("SELECT COUNT(*) FROM events WHERE cluster_id IS NOT NULL").fetchone()[0]
    noise = cur.execute("SELECT COUNT(*) FROM events WHERE cluster_id LIKE 'noise-%'").fetchone()[0]
    real_clusters = cur.execute(
        "SELECT COUNT(DISTINCT cluster_id) FROM events WHERE cluster_id NOT LIKE 'noise-%' AND cluster_id IS NOT NULL"
    ).fetchone()[0]

    print(f"  Total rows:                {total:,}")
    print(f"  Rows with cluster_id set:  {clustered:,}")
    print(f"  Rows in real clusters:     {clustered - noise:,}")
    print(f"  Singleton (noise) markers: {noise:,}")
    print(f"  Distinct real clusters:    {real_clusters:,}")

    conn.close()
    print("\nDone.")
    # The heatmap cache, danger zones and forecast all count unique incidents,
    # so they must be rebuilt whenever cluster_id changes.
    print("Next steps: build_heatmap_cache.py, build_danger_zones.py, build_forecast.py")


if __name__ == '__main__':
    main()