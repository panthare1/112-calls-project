"""
Takes the clustered CSV and adds the cluster_id column to events.db.
Safe to re-run; uses a transaction so partial writes don't corrupt the db.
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

    print(f"\nConnecting to {db_path}...")
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()

    # Check if cluster_id column already exists
    existing_cols = [row[1] for row in cur.execute("PRAGMA table_info(events)").fetchall()]
    if 'cluster_id' in existing_cols:
        print("  cluster_id column already exists — will overwrite values.")
    else:
        print("  Adding cluster_id column...")
        cur.execute("ALTER TABLE events ADD COLUMN cluster_id TEXT")
        conn.commit()

    # Index on cluster_id for fast lookups by cluster
    print("  Ensuring index on cluster_id...")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_cluster ON events(cluster_id)")
    # Index on incident_id: the UPDATE below looks rows up by incident_id.
    # Without this, each of the ~2M updates scans the whole table and the
    # script effectively never finishes.
    print("  Ensuring index on incident_id...")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_incident ON events(incident_id)")
    conn.commit()

    # Update rows in batches using incident_id as the join key
    print("\nUpdating rows...")
    t = time.time()
    updates = list(zip(df['cluster_id'].astype(object).where(df['cluster_id'].notna(), None),
                       df['incident_id']))

    # Wrap in a transaction for atomicity and speed
    cur.execute("BEGIN")
    cur.executemany(
        "UPDATE events SET cluster_id = ? WHERE incident_id = ?",
        updates
    )
    conn.commit()
    print(f"  Updated {len(updates):,} rows in {time.time() - t:.1f}s")

    # "Covering" indexes for the API (server.py). Each one contains every column
    # its query needs, so SQLite can answer from the small index alone instead of
    # reading the big table. Created AFTER the UPDATE so the update isn't slowed
    # down by keeping them in sync row by row.
    print("\nEnsuring covering indexes for the API...")
    # /stats/by-type?dedupe=true (no year filter)
    cur.execute("CREATE INDEX IF NOT EXISTS idx_type_cluster "
                "ON events(higher_level_incident_type, cluster_id)")
    # /stats/by-type?dedupe=true&year=...
    cur.execute("CREATE INDEX IF NOT EXISTS idx_year_type_cluster "
                "ON events(year, higher_level_incident_type, cluster_id)")
    # /heatmap: scan a latitude range, everything else is read from the index
    cur.execute("CREATE INDEX IF NOT EXISTS idx_geo_cover "
                "ON events(latitude, longitude, higher_level_incident_type, year, cluster_id)")
    conn.commit()

    # ANALYZE saves statistics about the indexes so SQLite's query planner
    # can pick the best one for each query.
    print("  Running ANALYZE...")
    cur.execute("ANALYZE")
    conn.commit()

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
    # The heatmap cache counts unique incidents, so it must be rebuilt
    # whenever cluster_id changes.
    print("Next step: run build_heatmap_cache.py to rebuild the heatmap cache.")


if __name__ == '__main__':
    main()