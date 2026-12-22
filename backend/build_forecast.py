"""One-time script: build backend/forecast.db with monthly history, backtest and forecasts.

Run from the backend folder:   python build_forecast.py
Re-run it whenever events.db (or its cluster_id column) changes.

What it does, step by step:
1. Reads every row of events.db (read-only) and keeps ONE row per unique
   incident, because duplicate calls about the same incident share a cluster_id
   (see README_CLUSTERING.md). Counting rows would overcount incidents.
2. Counts unique incidents per month, per higher_level_incident_type and "ALL".
3. Finds months that are missing or only partly recorded and leaves them out.
4. Backtest: pretends the last 6 complete months are unknown, forecasts them
   with two simple methods, and measures the error (MAPE) of each.
5. Picks the better method per type and forecasts the next 6 months.

The data only has YEAR and MONTH (no day/hour) and covers about two years, so
we deliberately use simple, explainable methods instead of machine learning.
(Separate from the /predict ML model trained in train_predictor.ipynb.)
"""
import sqlite3
from pathlib import Path

import pandas as pd

HERE = Path(__file__).parent
EVENTS_DB = HERE / "events.db"
FORECAST_DB = HERE / "forecast.db"

HOLDOUT_MONTHS = 6      # how many recent months the backtest hides
FORECAST_MONTHS = 6     # how far ahead we forecast
# A month with fewer incidents than 80% of the typical (median) month is treated
# as partial: probably data collection started/stopped in the middle of it.
PARTIAL_THRESHOLD = 0.8

METHOD_NAMES = {
    "seasonal_naive": "Seasonal naive (same month last year)",
    "seasonal_profile": "Seasonal profile (12-month level x month-of-year factor)",
}


# ---------------------------------------------------------------- small helpers
def month_index(year, month):
    """Turn (year, month) into one number so months can be added/subtracted."""
    return year * 12 + (month - 1)


def from_index(idx):
    """Opposite of month_index."""
    return idx // 12, idx % 12 + 1


def label(idx):
    year, month = from_index(idx)
    return f"{year}-{month:02d}"


# ---------------------------------------------------------------- step 1: data
def load_incidents():
    """One row per (incident, type), with a flag marking one row per incident.

    Why not simply one row per cluster? A few clusters (~3k) contain calls of
    two different higher-level types (e.g. a 'wildcard' call joined a police
    cluster). COUNT(DISTINCT cluster_id) per type counts such a cluster once in
    EACH type, so we keep one row per (cluster, type) to match that exactly.
    `is_first` = 1 on exactly one row per cluster, so SUM(is_first) gives the
    "ALL types" count without counting those mixed clusters twice.
    """
    conn = sqlite3.connect(f"file:{EVENTS_DB.as_posix()}?mode=ro", uri=True)
    conn.execute("PRAGMA busy_timeout = 10000")  # wait if another process is busy
    # cluster_id IS NULL = training/admin calls and operator-marked duplicates:
    # not real incidents, so they are left out (same as COUNT(DISTINCT) does).
    df = pd.read_sql_query(
        """SELECT rowid AS rid, cluster_id, higher_level_incident_type AS event_type,
                  year, month, latitude, longitude
           FROM events WHERE cluster_id IS NOT NULL ORDER BY rowid""",
        conn,
    )
    conn.close()

    per_type = df.drop_duplicates(["cluster_id", "event_type"]).copy()
    # keep="first" + ORDER BY rowid -> the earliest call of each cluster is "first"
    per_type["is_first"] = (~per_type.duplicated("cluster_id")).astype(int)
    return per_type.drop(columns=["rid", "cluster_id"])


# ---------------------------------------------------------------- step 3: partial months
def find_complete_months(all_counts):
    """all_counts: {month_index: incidents} for ALL types.
    Returns (complete month indexes, list of (index, reason) that were dropped)."""
    median = pd.Series(all_counts).median()
    first, last = min(all_counts), max(all_counts)
    complete, dropped = [], []
    for idx in range(first, last + 1):
        n = all_counts.get(idx, 0)
        if n == 0:
            dropped.append((idx, "missing (no data)"))
        elif n < PARTIAL_THRESHOLD * median:
            dropped.append((idx, f"partial ({n:,} vs typical {median:,.0f})"))
        else:
            complete.append(idx)
    return complete, dropped


# ---------------------------------------------------------------- step 4: methods
def last_12_months(history, before):
    """Values of the complete months in the 12 calendar months before `before`."""
    return {i: v for i, v in history.items() if before - 12 <= i < before}


def seasonal_naive(history, targets):
    """Baseline A: next March = last March. The simplest seasonal forecast.
    If last year's month is missing/partial we fall back to the plain average
    of the last 12 months (and say so in the method label)."""
    start = min(targets)
    recent = last_12_months(history, start)
    fallback = sum(recent.values()) / len(recent)
    out = {}
    for t in targets:
        if t - 12 in history:
            out[t] = (history[t - 12], "seasonal_naive")
        else:
            out[t] = (fallback, "seasonal_naive (fallback: 12-month average)")
    return out


def seasonal_factors(history):
    """How busy each calendar month is compared with an average month.
    e.g. factor 1.10 for July = July usually has 10% more incidents than average.
    Computed as: month's value / average of all history months, averaged over
    the years we have that month for."""
    overall = sum(history.values()) / len(history)
    ratios = {}
    for idx, value in history.items():
        ratios.setdefault(from_index(idx)[1], []).append(value / overall)
    return {m: sum(r) / len(r) for m, r in ratios.items()}


def seasonal_profile(history, targets):
    """Baseline B: level x seasonal factor.
    level = average of the last 12 months AFTER removing the season from each
    one (value / its factor). Removing the season matters because our 12-month
    window has gaps: without it, a window missing a quiet month would look busy.
    forecast = level x factor of the target calendar month."""
    factors = seasonal_factors(history)
    recent = last_12_months(history, min(targets))
    level = sum(v / factors[from_index(i)[1]] for i, v in recent.items()) / len(recent)
    out = {}
    for t in targets:
        f = factors.get(from_index(t)[1])
        if f is None:  # never saw this calendar month: assume an average month
            out[t] = (level, "seasonal_profile (no history for this month: factor 1.0)")
        else:
            out[t] = (level * f, "seasonal_profile")
    return out


METHODS = {"seasonal_naive": seasonal_naive, "seasonal_profile": seasonal_profile}


def mape(actual, predicted):
    """Mean Absolute Percentage Error: on average, how many % the forecast was off."""
    errors = [abs(a - p) / a for a, p in zip(actual, predicted) if a > 0]
    return 100 * sum(errors) / len(errors) if errors else None


# ---------------------------------------------------------------- main
def main():
    print("Reading events.db (read-only)...")
    inc = load_incidents()
    inc["midx"] = inc["year"] * 12 + inc["month"] - 1

    # Unique incidents per (type, month). ALL uses is_first (see load_incidents).
    by_type = inc.groupby(["event_type", "midx"]).size()
    all_counts = inc[inc["is_first"] == 1].groupby("midx").size().to_dict()

    complete, dropped = find_complete_months(all_counts)
    print(f"\nData spans {label(min(all_counts))} .. {label(max(all_counts))}")
    print("Left out of training (missing or partial months):")
    for idx, reason in dropped:
        print(f"  {label(idx)}: {reason}")
    print(f"Complete months used: {len(complete)} "
          f"({label(complete[0])} .. {label(complete[-1])})")

    # history[type] = {month_index: incidents} over complete months only.
    # A month with 0 incidents of a type is a real 0, so fill it in.
    types = ["ALL"] + sorted(by_type.index.get_level_values(0).unique())
    history = {"ALL": {i: int(all_counts[i]) for i in complete}}
    for t in types[1:]:
        series = by_type.loc[t]
        history[t] = {i: int(series.get(i, 0)) for i in complete}

    test = complete[-HOLDOUT_MONTHS:]
    train_months = [i for i in complete if i < test[0]]
    last = complete[-1]
    future = list(range(last + 1, last + 1 + FORECAST_MONTHS))

    backtest_rows, forecast_rows, chosen = [], [], {}
    for t in types:
        hist = history[t]
        train = {i: hist[i] for i in train_months}
        actual = [hist[i] for i in test]
        scores = {}
        for name, fn in METHODS.items():
            pred = fn(train, test)
            scores[name] = mape(actual, [pred[i][0] for i in test])
            backtest_rows.append((t, name, scores[name]))

        valid = {k: v for k, v in scores.items() if v is not None}
        if not valid:  # e.g. a type that was 0 in every test month
            continue
        # min() keeps the first on a tie -> seasonal naive (the simpler one) wins ties
        best = min(valid, key=valid.get)
        err = valid[best]
        chosen[t] = (best, err)

        # Final forecast: same method, now trained on ALL complete months.
        # Uncertainty band = +/- the method's typical backtest error (MAPE).
        pred = METHODS[best](hist, future)
        for i in future:
            value, method_label = pred[i]
            y, m = from_index(i)
            forecast_rows.append((t, y, m, round(value),
                                  # a count can't go below 0, even if the error is >100%
                                  max(0, round(value * (1 - err / 100))),
                                  round(value * (1 + err / 100)), method_label))

    # Monthly history table: every month that has data, flagged complete or not
    # (the API shows only complete ones; partial ones are kept for transparency).
    history_rows = []
    complete_set = set(complete)
    for t in types:
        counts = all_counts if t == "ALL" else by_type.loc[t].to_dict()
        for i in sorted(all_counts):
            y, m = from_index(i)
            history_rows.append((t, y, m, int(counts.get(i, 0)), int(i in complete_set)))

    write_db(inc, history_rows, backtest_rows, forecast_rows, chosen, dropped, test)
    print_summary(types, backtest_rows, chosen, forecast_rows, test)


def write_db(inc, history_rows, backtest_rows, forecast_rows, chosen, dropped, test):
    tmp = FORECAST_DB.with_suffix(".db.tmp")
    if tmp.exists():
        tmp.unlink()
    conn = sqlite3.connect(tmp)
    conn.executescript("""
        CREATE TABLE monthly_history(event_type TEXT, year INT, month INT,
                                     incidents INT, complete INT);
        CREATE TABLE backtest(event_type TEXT, method TEXT, mape REAL);
        CREATE TABLE chosen_method(event_type TEXT PRIMARY KEY, method TEXT, mape REAL);
        CREATE TABLE forecast(event_type TEXT, year INT, month INT,
                              expected INT, low INT, high INT, method TEXT);
        CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT);
    """)
    conn.executemany("INSERT INTO monthly_history VALUES (?,?,?,?,?)", history_rows)
    conn.executemany("INSERT INTO backtest VALUES (?,?,?)", backtest_rows)
    conn.executemany("INSERT INTO chosen_method VALUES (?,?,?)",
                     [(t, m, e) for t, (m, e) in chosen.items()])
    conn.executemany("INSERT INTO forecast VALUES (?,?,?,?,?,?,?)", forecast_rows)
    conn.executemany("INSERT INTO meta VALUES (?,?)", [
        ("excluded_months", ", ".join(f"{label(i)} ({r})" for i, r in dropped)),
        ("backtest_months", f"{label(test[0])} .. {label(test[-1])}"),
        # Edges of all the data: the API uses them to spot a box that covers
        # the whole country (then the answer is simply the national one).
        ("min_lat", str(inc["latitude"].min())), ("max_lat", str(inc["latitude"].max())),
        ("min_lon", str(inc["longitude"].min())), ("max_lon", str(inc["longitude"].max())),
    ])

    # Per-incident table for map-area questions. Why copy this out of events.db?
    # events.db's covering index has `year` but not `month`, so a monthly count
    # for a Vilnius-sized box had to jump into the big table ~400k times (~2 s).
    # Here every row already stands for unique incidents, so the area query is a
    # plain SUM over one slice of the table (no slow COUNT(DISTINCT)).
    # To keep the file small, incidents at the exact same spot/type/month are
    # merged into one row with a count `n`, and the table is WITHOUT ROWID with
    # all columns in the primary key: the table itself is the (covering) index.
    cols = ["latitude", "longitude", "event_type", "year", "month", "is_first"]
    grouped = inc.groupby(cols).size().reset_index(name="n")
    conn.execute("""CREATE TABLE incidents(latitude REAL, longitude REAL,
                    event_type TEXT, year INT, month INT, is_first INT, n INT,
                    PRIMARY KEY (latitude, longitude, event_type, year, month, is_first)
                    ) WITHOUT ROWID""")
    conn.executemany("INSERT INTO incidents VALUES (?,?,?,?,?,?,?)",
                     grouped.itertuples(index=False, name=None))
    conn.commit()
    conn.close()
    tmp.replace(FORECAST_DB)  # swap in only when complete, so the API never sees half a file


def print_summary(types, backtest_rows, chosen, forecast_rows, test):
    print(f"\nBacktest: forecast {label(test[0])} .. {label(test[-1])} from earlier data")
    print(f"{'type':<22}{'naive MAPE':>12}{'profile MAPE':>14}   chosen")
    scores = {(t, m): e for t, m, e in backtest_rows}
    fmt = lambda e: "n/a" if e is None else f"{e:.1f}%"
    for t in types:
        best = chosen.get(t, ("none", None))[0]
        print(f"{t:<22}{fmt(scores[(t, 'seasonal_naive')]):>12}"
              f"{fmt(scores[(t, 'seasonal_profile')]):>14}   {best}")

    print("\nForecast for ALL types (unique incidents, Lithuania):")
    for t, y, m, exp, low, high, method in forecast_rows:
        if t == "ALL":
            print(f"  {y}-{m:02d}: {exp:>7,}  (range {low:,} .. {high:,})  [{method}]")
    print(f"\nWrote {FORECAST_DB}")


if __name__ == "__main__":
    main()
