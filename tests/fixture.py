"""SYNTHETIC rows for code tests only. Not NYC data; never use for findings."""
import numpy as np
import pandas as pd


def make(n=4000, seed=1):
    r = np.random.default_rng(seed)
    pick = lambda v: r.choice(np.array(v, dtype=object), n)
    df = pd.DataFrame({
        "collision_id": [str(i) for i in range(n)],
        "crash_date": r.choice(pd.date_range("2024-01-01", "2024-12-31"), n),
        "hour": r.integers(0, 24, n).astype(float),
        "borough": pick(["BRONX", "BROOKLYN", "QUEENS", None]),
        "latitude": r.uniform(40.6, 40.8, n), "longitude": r.uniform(-74, -73.8, n),
        "on_street_name": pick(["A ST", "B AVE", None]),
        "on_street_clean": pick(["A ST", "B AVE", None]), "cross_street_clean": pick(["C RD", None]),
        "borough_source": pick(["reported", "missing"]), "street_source": pick(["reported", "off_street_name"]),
        "n_vehicles": r.integers(1, 4, n), "iforest_score": r.random(n),
    })
    df.loc[:50, ["hour", "latitude", "longitude"]] = np.nan
    for u in ("pedestrians", "cyclist", "motorist"):
        df[f"number_of_{u}_injured"] = r.poisson(0.2, n)
        df[f"number_of_{u}_killed"] = (r.random(n) < 0.003).astype(int)
    for kind in ("injured", "killed"):
        df[f"number_of_persons_{kind}"] = df[[f"number_of_{u}_{kind}" for u in ("pedestrians", "cyclist", "motorist")]].sum(axis=1)
    for i in range(1, 6):
        df[f"contributing_factor_vehicle_{i}_clean"] = pick(["Unsafe Speed", "Illness", None])
    for s in ("1", "2", "_3", "_4", "_5"):
        df[f"vehicle_type_code{s}_clean"] = pick(["Sedan", "Bike", None])
    for c in ("mass_casualty", "outlier_injured", "outlier_killed", "isolated_location", "iforest_outlier", "is_outlier_day"):
        df[c] = r.random(n) < 0.02
    return df
