import pandas as pd
import sqlite3

print("Loading final CSV...")
df = pd.read_csv('112_final.csv', encoding='utf-8')
print(f"Loaded {len(df):,} rows")
print("Columns:", df.columns.tolist())

# Create / overwrite the SQLite database
print("Building SQLite database...")
conn = sqlite3.connect('events.db')

# Write the dataframe into a table called 'events'
df.to_sql('events', conn, if_exists='replace', index=False)

# Create indexes so queries are fast
cur = conn.cursor()
cur.execute("CREATE INDEX idx_year_month ON events(year, month)")
# No separate type or (latitude, longitude) index here: inject_clusters.py
# later creates idx_type_cluster and idx_geo_cover, which start with those same
# columns and so do the same job (an index on (a, b) also works for "a" alone).
# Keeping both would just waste ~100 MB.
# No data_quality_flag index either: 93% of rows are 'ok', so for
# "WHERE data_quality_flag = 'ok'" (the /stats/by-month, by-higher-type and
# by-year-and-type charts) an index is no faster than reading everything.
# Those three answers are cached in memory by server.py instead.
conn.commit()

# Verify the table was created and has the expected number of rows
row_count = cur.execute("SELECT COUNT(*) FROM events").fetchone()[0]
print(f"Database built. 'events' table has {row_count:,} rows.")

# Show a sample query: counts by higher-level type
print("\nSample query — events per higher-level type:")
for row in cur.execute("""
    SELECT higher_level_incident_type, COUNT(*) as n
    FROM events
    GROUP BY higher_level_incident_type
    ORDER BY n DESC
    LIMIT 5
"""):
    print(f"  {row[0]}: {row[1]:,}")

conn.close()
print("\nDone. Created events.db")