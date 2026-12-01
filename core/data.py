"""Pure pandas logic: loading, filtering, aggregation. No Streamlit imports."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
UNKNOWN = "UNKNOWN"
INJ, KIL = "number_of_persons_injured", "number_of_persons_killed"
ROAD_USERS = {
    "Pedestrians": ("number_of_pedestrians_injured", "number_of_pedestrians_killed"),
    "Cyclists": ("number_of_cyclist_injured", "number_of_cyclist_killed"),
    "Motorists": ("number_of_motorist_injured", "number_of_motorist_killed"),
}
COUNTS = [INJ, KIL] + [c for pair in ROAD_USERS.values() for c in pair]
REQUIRED = ["collision_id", "crash_date", "hour", "borough"] + COUNTS
FACTORS = [f"contributing_factor_vehicle_{i}_clean" for i in range(1, 6)]
VEHICLES = [f"vehicle_type_code{s}_clean" for s in ("1", "2", "_3", "_4", "_5")]
FLAGS = {
    "mass_casualty": "Mass casualty (5+ injured)",
    "outlier_injured": "Injury-count outlier (notebook Tukey rule)",
    "outlier_killed": "2+ killed",
    "isolated_location": "Isolated location",
    "iforest_outlier": "Isolation Forest",
}
BOOLS = list(FLAGS) + ["is_outlier_day", "any_outlier_flag"]
OPTIONAL = [
    "latitude", "longitude", "zip_code", "on_street_name", "cross_street_name", "off_street_name",
    "on_street_clean", "cross_street_clean", "intersection", "borough_source", "street_source",
    "n_vehicles", "n_factors", "iforest_score",
] + FACTORS + VEHICLES + BOOLS
SEVERITY = ["No injury", "Injury", "Serious (5+ injured)", "Fatal"]


def prepare(raw: pd.DataFrame) -> pd.DataFrame:
    """Validate and type the notebook's cleaned table. No re-cleaning or imputation."""
    missing = [c for c in REQUIRED if c not in raw.columns]
    if missing:
        raise ValueError("Missing required columns: " + ", ".join(missing)
                         + ". Use nyc_crashes_2024_clean.csv saved by section 4 of the notebook.")
    df = raw[[c for c in raw.columns if c in set(REQUIRED + OPTIONAL)]].copy()
    df["crash_date"] = pd.to_datetime(df["crash_date"], errors="coerce").dt.normalize()
    df = df[df["crash_date"].notna()].reset_index(drop=True)
    for c in COUNTS:
        df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0).clip(lower=0).astype("int32")
    hour = pd.to_numeric(df["hour"], errors="coerce")
    df["hour"] = hour.where(hour.between(0, 23))
    df["weekday"] = df["crash_date"].dt.day_name()
    df["borough"] = df["borough"].astype("string").str.strip().str.upper().fillna(UNKNOWN).astype(str)
    for c in ("latitude", "longitude", "n_vehicles", "n_factors", "iforest_score"):
        if c in df:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    for c in BOOLS:
        if c in df:
            df[c] = df[c].astype("string").str.lower().isin(["true", "1", "1.0"]).astype(bool)
    df["severity"] = np.select(
        [df[KIL] > 0, df[INJ] >= 5, df[INJ] > 0], ["Fatal", SEVERITY[2], "Injury"], "No injury")
    # Same definition as the notebook: sorted pair of normalised on/cross street names.
    if "intersection" not in df and {"on_street_clean", "cross_street_clean"} <= set(df.columns):
        df["intersection"] = [
            " & ".join(sorted([str(a), str(b)])) if pd.notna(a) and pd.notna(b) else None
            for a, b in zip(df["on_street_clean"], df["cross_street_clean"])]
    return df


def load(source) -> pd.DataFrame:
    wanted = set(REQUIRED + OPTIONAL)
    compression = "infer"
    if str(getattr(source, "name", "")).endswith(".gz"):
        compression = "gzip"
    return prepare(pd.read_csv(source, usecols=lambda c: c in wanted, low_memory=False,
                               dtype={"collision_id": str}, compression=compression))


def long_values(df: pd.DataFrame, cols: list[str], name: str) -> pd.DataFrame:
    """One row per (crash, distinct value), as in the notebook's fac_crash table. Index = df row."""
    present = [c for c in cols if c in df]
    if not present or df.empty:
        return pd.DataFrame({"row": pd.Series(dtype=int), name: pd.Series(dtype=str)})
    parts = [df[c].dropna() for c in present]
    s = pd.concat(parts).astype(str)
    out = pd.DataFrame({"row": s.index, name: s.to_numpy()})
    return out.drop_duplicates()


@dataclass(frozen=True)
class Filters:
    start: object = None
    end: object = None
    boroughs: tuple = ()
    weekdays: tuple = ()
    hours: tuple = (0, 23)
    factors: tuple = ()
    vehicles: tuple = ()
    severity: tuple = ()
    road_users: tuple = ()


def apply_filters(df: pd.DataFrame, f: Filters) -> pd.DataFrame:
    """Empty selection means 'all'. Within a filter: OR. Between filters: AND."""
    m = pd.Series(True, index=df.index)
    if f.start is not None:
        m &= df["crash_date"] >= pd.Timestamp(f.start)
    if f.end is not None:
        m &= df["crash_date"] <= pd.Timestamp(f.end)
    for col, values in (("borough", f.boroughs), ("weekday", f.weekdays), ("severity", f.severity)):
        if values:
            m &= df[col].isin(values)
    if tuple(f.hours) != (0, 23):  # full range keeps rows with unknown hour
        m &= df["hour"].between(*f.hours)
    for cols, values in ((FACTORS, f.factors), (VEHICLES, f.vehicles)):
        if values:
            hit = pd.Series(False, index=df.index)
            for c in cols:
                if c in df:
                    hit |= df[c].isin(values)
            m &= hit
    if f.road_users:
        hit = pd.Series(False, index=df.index)
        for user in f.road_users:
            i, k = ROAD_USERS[user]
            hit |= (df[i] > 0) | (df[k] > 0)
        m &= hit
    return df[m]


def kpis(df: pd.DataFrame) -> dict:
    n = len(df)
    return {
        "crashes": n,
        "injured": int(df[INJ].sum()),
        "killed": int(df[KIL].sum()),
        "injury_rate": float((df[INJ] > 0).mean() * 100) if n else 0.0,
        "fatal_per_1000": float((df[KIL] > 0).mean() * 1000) if n else 0.0,
    }


def summarise(df: pd.DataFrame, key: str) -> pd.DataFrame:
    """Crash, casualty and rate table by any column."""
    t = (df.assign(_i=df[INJ] > 0, _f=df[KIL] > 0)
           .groupby(key, observed=True)
           .agg(crashes=("_i", "size"), injuries=(INJ, "sum"), deaths=(KIL, "sum"),
                injury_crashes=("_i", "sum"), fatal_crashes=("_f", "sum")))
    t["injuries_per_crash"] = t["injuries"] / t["crashes"]
    t["injury_crash_pct"] = t["injury_crashes"] / t["crashes"] * 100
    t["fatal_per_1000"] = t["fatal_crashes"] / t["crashes"] * 1000
    return t.reset_index()


def wilson(k, n, z=1.96):
    k, n = np.asarray(k, float), np.asarray(n, float)
    p = k / n
    d = 1 + z**2 / n
    centre = (p + z**2 / (2 * n)) / d
    half = z * np.sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / d
    return centre - half, centre + half


def calendar_days(start, end, weekdays=()) -> pd.DatetimeIndex:
    days = pd.date_range(start, end)
    return days[days.day_name().isin(weekdays)] if weekdays else days


def leader(table: pd.DataFrame, label: str, value: str):
    """(names, value) of the top row(s); reports ties. None when nothing is above zero."""
    if table.empty or not table[value].max() > 0:
        return None
    top = table[value].max()
    return ", ".join(table.loc[table[value] == top, label].astype(str)), top
