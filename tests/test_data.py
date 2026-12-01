import io

import pandas as pd
import pytest

from core import data as D
from tests.fixture import make

DF = D.prepare(make())
CASES = {
    "boroughs": (("BRONX",), lambda d: d.borough.eq("BRONX").all()),
    "weekdays": (("Friday",), lambda d: d.weekday.eq("Friday").all()),
    "severity": (("Fatal",), lambda d: (d[D.KIL] > 0).all()),
    "hours": ((8, 10), lambda d: d.hour.between(8, 10).all()),
    "factors": (("Illness",), lambda d: d[D.FACTORS].eq("Illness").any(axis=1).all()),
    "vehicles": (("Bike",), lambda d: d[D.VEHICLES].eq("Bike").any(axis=1).all()),
    "road_users": (("Cyclists",), lambda d: ((d.number_of_cyclist_injured + d.number_of_cyclist_killed) > 0).all()),
}


@pytest.mark.parametrize("name", CASES)
def test_each_filter(name):
    value, ok = CASES[name]
    out = D.apply_filters(DF, D.Filters(**{name: value}))
    assert 0 < len(out) < len(DF) and ok(out)


def test_dates_no_filter_and_empty():
    assert len(D.apply_filters(DF, D.Filters())) == len(DF)
    out = D.apply_filters(DF, D.Filters(start="2024-03-01", end="2024-03-31"))
    assert out.crash_date.dt.month.eq(3).all() and len(out)
    empty = D.apply_filters(DF, D.Filters(boroughs=("NOWHERE",)))
    assert empty.empty and D.kpis(empty)["crashes"] == 0
    assert D.long_values(empty, D.FACTORS, "factor").empty


def test_kpis_and_factor_dedup():
    assert D.kpis(DF)["injured"] == DF[D.INJ].sum()
    long = D.long_values(DF, D.FACTORS, "factor")
    assert not long.duplicated().any()
    assert (long.factor == "Illness").sum() == DF[D.FACTORS].eq("Illness").any(axis=1).sum()


def test_csv_roundtrip_and_bad_file():
    out = D.load(io.StringIO(make(100).to_csv(index=False)))
    assert len(out) == 100 and out.mass_casualty.dtype == bool and "intersection" in out
    with pytest.raises(ValueError):
        D.prepare(pd.DataFrame({"x": [1]}))
