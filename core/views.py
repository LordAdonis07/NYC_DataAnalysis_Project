"""The seven pages. Every function receives only the filtered dataframe."""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from . import charts, data as D
from .theme import USER_COLORS, header, insight, kpi_row, section, show

NO_DATA = "No data available for the selected filters"


def _share(part, whole):
    return f"{part / whole * 100:.1f}%" if whole else "n/a"


def _table(t, names):
    st.dataframe(t[list(names)].rename(columns=names).round(2), hide_index=True)


def overview(df, ctx):
    header("01", "Overview", "The shape of a crash record.",
           "Headline measures and trends for the current selection.")
    k = D.kpis(df)
    kpi_row([("Crashes", f"{k['crashes']:,}"), ("Persons injured", f"{k['injured']:,}"),
             ("Persons killed", f"{k['killed']:,}"), ("Crashes with injury", f"{k['injury_rate']:.1f}%"),
             ("Fatal crashes / 1,000", f"{k['fatal_per_1000']:.2f}")])
    b = D.summarise(df, "borough").sort_values("crashes", ascending=False)
    known = b[b.borough != D.UNKNOWN]
    top = D.leader(known, "borough", "crashes")
    insight((f"{top[0].title()}: most crashes among records with a known borough, {int(top[1]):,} "
             f"({_share(top[1], known.crashes.sum())}). " if top else "No known borough in this selection. ")
            + "These are counts, not exposure-adjusted risk: traffic volume and population are not in the data.")
    section("Daily crashes", "Calendar days in the date range (and weekday filter); days with no matching crash show as zero.")
    daily = df.groupby("crash_date").size().reindex(D.calendar_days(*ctx["dates"], ctx["weekdays"]), fill_value=0)
    show(charts.line(daily.index, daily.values, "Crashes"), 320, "ov_daily")
    left, right = st.columns(2, gap="large")
    with left:
        section("Crashes by borough", "UNKNOWN: no borough after the notebook's imputation.")
        show(charts.bar(b, "borough", "crashes", True, "Crashes"), key="ov_borough")
    with right:
        section("Severity mix", "Mutually exclusive: Fatal takes priority over 5+ injured, then any injury.")
        s = df.severity.value_counts().reindex(D.SEVERITY, fill_value=0).rename_axis("level").reset_index(name="crashes")
        show(charts.bar(s, "level", "crashes", True, "Crashes"), key="ov_severity")


def geography(df, ctx):
    header("02", "Geography", "Where collisions concentrate.",
           "Grid hotspots use coordinates rounded to 3 decimals (roughly 110 m north-south), as in the notebook.")
    if not {"latitude", "longitude"} <= set(df.columns):
        st.info("This file has no latitude/longitude columns, so maps are unavailable.")
        geo = df.iloc[0:0]
    else:
        geo = df.dropna(subset=["latitude", "longitude"])
    kpi_row([("Mappable crashes", f"{len(geo):,}"), ("Coordinate coverage", _share(len(geo), len(df)))])
    if geo.empty:
        st.info("No crashes in this selection have usable coordinates.")
    else:
        street = geo["on_street_name"] if "on_street_name" in geo else pd.Series("Unnamed", index=geo.index)
        g = geo.assign(lat=geo.latitude.round(3), lon=geo.longitude.round(3), street=street.fillna("Unnamed"))
        cells = (g.groupby(["lat", "lon"]).agg(crashes=(D.INJ, "size"), injuries=(D.INJ, "sum"),
                                               deaths=(D.KIL, "sum")).reset_index())
        # Most frequent street per cell, computed without a slow per-group apply.
        names = (g.groupby(["lat", "lon", "street"]).size().reset_index(name="n")
                  .sort_values(["n", "street"], ascending=[False, True]).drop_duplicates(["lat", "lon"]))
        cells = cells.merge(names[["lat", "lon", "street"]], on=["lat", "lon"])
        busiest = cells.nlargest(1, "crashes").iloc[0]
        insight(f"Busiest grid cell: {int(busiest.crashes):,} crashes, most often recorded on {busiest.street}. "
                "Long highway segments spread crashes across many cells, and repeated geocoded points can inflate one.")
        mode = st.radio("Map layer", ["Density", "Crash hotspots", "Injury hotspots", "Fatalities"], horizontal=True)
        if mode == "Density":
            show(charts.density_map(cells), 620, "geo_map")
        else:
            value = {"Crash hotspots": "crashes", "Injury hotspots": "injuries", "Fatalities": "deaths"}[mode]
            points = cells[cells[value] > 0].nlargest(1500, value)
            if points.empty:
                st.info(f"No {value} to map in this selection.")
            else:
                st.caption(f"Showing the top {len(points):,} cells by {value}.")
                show(charts.bubble_map(points, value, mode), 620, "geo_map")
        section("Top grid cells")
        _table(cells.nlargest(10, "crashes"), {"street": "Main street", "lat": "Latitude", "lon": "Longitude",
               "crashes": "Crashes", "injuries": "Injured", "deaths": "Killed"})
    left, right = st.columns(2, gap="large")
    with left:
        section("Top streets", "Includes street names imputed by the notebook; see Methodology.")
        if "on_street_name" in df and df.on_street_name.notna().any():
            t = D.summarise(df.dropna(subset=["on_street_name"]), "on_street_name").nlargest(12, "crashes")
            show(charts.bar(t, "on_street_name", "crashes", True, "Crashes"), 430, "geo_street")
        else:
            st.info("No street names in this selection.")
    with right:
        section("Top intersections", "Named on-street and cross-street pairs only.")
        if "intersection" in df and df.intersection.notna().any():
            t = D.summarise(df.dropna(subset=["intersection"]), "intersection").nlargest(12, "crashes")
            show(charts.bar(t, "intersection", "crashes", True, "Crashes"), 430, "geo_inter")
        else:
            st.info("No named intersections in this selection.")
    section("Borough comparison")
    _table(D.summarise(df, "borough").sort_values("crashes", ascending=False),
           {"borough": "Borough", "crashes": "Crashes", "injuries": "Injured", "deaths": "Killed",
            "injuries_per_crash": "Injuries / crash", "fatal_per_1000": "Fatal crashes / 1,000"})


def temporal(df, ctx):
    header("03", "Time", "When volume and severity diverge.",
           "Frequency and harm per crash are different questions.")
    timed = df.dropna(subset=["hour"]).assign(hour=lambda d: d.hour.astype(int))
    days = D.calendar_days(*ctx["dates"], ctx["weekdays"])
    n_days = pd.Series(days.day_name()).value_counts()
    wd = D.summarise(df, "weekday").set_index("weekday").reindex([d for d in D.WEEKDAYS if d in n_days.index])
    wd["per_day"] = wd.crashes.fillna(0) / n_days.reindex(wd.index)
    wd = wd.reset_index()
    section("Average crashes per calendar day", "Corrects for unequal numbers of each weekday in the date range.")
    show(charts.bar(wd.fillna({"per_day": 0}), "weekday", "per_day", False, "Crashes per day", ",.1f"), key="t_wd")
    month = df.groupby(df.crash_date.dt.to_period("M")).size()
    periods = pd.Series(days.to_period("M")).value_counts().sort_index()
    m = pd.DataFrame({"month": periods.index.strftime("%b %Y"),
                      "per_day": (month.reindex(periods.index, fill_value=0) / periods).to_numpy()})
    section("Monthly pattern", "Daily average, so partial months stay comparable.")
    show(charts.bar(m, "month", "per_day", False, "Crashes per day", ",.1f"), key="t_month")
    if timed.empty:
        st.info("No usable crash times in this selection.")
        return
    h = D.summarise(timed, "hour")
    busy = D.leader(h, "hour", "crashes")
    eligible = h[h.crashes >= 100]
    risky = D.leader(eligible, "hour", "injury_crash_pct")
    insight(f"Most crashes by hour: {busy[0]}:00 ({int(busy[1]):,}). " + (
        f"Highest share of crashes with an injury, among hours with 100+ crashes: {risky[0]}:00 ({risky[1]:.1f}%)."
        if risky else "Too few crashes per hour (under 100) to rank injury rates reliably."))
    st.caption("Police times are often rounded, and unknown times may be entered as 00:00, which can inflate midnight.")
    section("Weekday x hour", "Crash count in each slot (not adjusted for the number of calendar days).")
    grid = pd.crosstab(timed.weekday, timed.hour).reindex(index=D.WEEKDAYS, columns=range(24), fill_value=0)
    show(charts.heatmap(grid, "Crashes"), 390, "t_heat")
    full = h.set_index("hour").reindex(range(24)).reset_index()
    left, right = st.columns(2, gap="large")
    with left:
        section("Crashes by hour")
        show(charts.bar(full.fillna({"crashes": 0}), "hour", "crashes", False, "Crashes"), key="t_hour")
    with right:
        section("Crashes with injury, by hour (%)")
        show(charts.bar(full, "hour", "injury_crash_pct", False, "%", ".1f"), key="t_inj")
    lo, hi = D.wilson(h.fatal_crashes, h.crashes)
    h["lo"], h["hi"] = lo * 1000, hi * 1000
    section("Fatal crashes per 1,000, with 95% Wilson interval",
            "Deaths are rare: overlapping or wide intervals mean hourly differences may be noise.")
    show(charts.interval(h, "hour", "fatal_per_1000", "lo", "hi", "Per 1,000 crashes"), key="t_fatal")


def factors(df, ctx):
    header("04", "Contributing factors", "What officers recorded.",
           "Recorded factors are not proven causes. A crash is counted once per factor; factors overlap, so do not add them up.")
    long = D.long_values(df, D.FACTORS, "factor")
    if long.empty:
        st.info("No usable contributing factors in this selection (or the cleaned factor columns are absent).")
        return
    covered = long.row.nunique()
    kpi_row([("Crashes with a usable factor", f"{covered:,}"), ("Coverage", _share(covered, len(df))),
             ("Distinct factors", f"{long.factor.nunique():,}")])
    t = D.summarise(long.join(df[[D.INJ, D.KIL]], on="row"), "factor").sort_values("crashes", ascending=False)
    top = D.leader(t, "factor", "crashes")
    insight(f"Most frequently recorded: {top[0]}, in {int(top[1]):,} crashes "
            f"({_share(top[1], len(df))} of the selection)."
            + (" Your factor filter keeps whole crashes, so co-recorded factors also appear." if ctx["factors"] else ""))
    n = st.slider("Number of factors shown", 5, 25, 12)
    left, right = st.columns(2, gap="large")
    for box, col, title in ((left, "crashes", "Crashes"), (right, "injuries", "Persons injured in those crashes")):
        with box:
            section(title)
            show(charts.bar(t.nlargest(n, col), "factor", col, True, title), 40 + 27 * n, f"f_{col}")
    section("Persons killed in crashes with each factor")
    fatal = t[t.deaths > 0].nlargest(n, "deaths")
    if fatal.empty:
        st.info("No fatalities are linked to a recorded factor in this selection.")
    else:
        show(charts.bar(fatal, "factor", "deaths", True, "Killed"), 80 + 27 * len(fatal), "f_deaths")
    minimum = st.number_input("Minimum crashes for rate rankings", 20, 5000, 100, 20)
    rated = t[t.crashes >= minimum]
    section("Share of crashes with at least one injury (%)", "Only factors meeting the minimum sample size.")
    if rated.empty:
        st.info("No factor meets the minimum sample size in this selection.")
    else:
        r = rated.nlargest(n, "injury_crash_pct")
        show(charts.bar(r, "factor", "injury_crash_pct", True, "%", ".1f"), 80 + 27 * len(r), "f_rate")
    with st.expander("Full factor table"):
        _table(t, {"factor": "Factor", "crashes": "Crashes", "injuries": "Injured", "deaths": "Killed",
                   "injury_crash_pct": "Injury crashes %", "fatal_per_1000": "Fatal crashes / 1,000"})


def road_users(df, ctx):
    header("05", "Road users", "Who is harmed.",
           "Motorists means vehicle occupants and drivers as recorded in the source data.")
    t = pd.DataFrame([{"user": u, "injured": int(df[i].sum()), "killed": int(df[k].sum())}
                      for u, (i, k) in D.ROAD_USERS.items()])
    harmed = t.injured + t.killed
    t["lethality"] = np.where(harmed > 0, t.killed / harmed.replace(0, 1) * 100, np.nan)
    kpi_row([(f"{r.user}: injured / killed", f"{r.injured:,} / {r.killed:,}") for r in t.itertuples()])
    most = D.leader(t, "user", "injured")
    deadly = D.leader(t.dropna(), "user", "lethality")
    insight((f"Most injuries among the three classified groups: {most[0]} ({int(most[1]):,}). " if most else
             "No classified injuries in this selection. ") +
            (f"Highest killed share of those harmed: {deadly[0]} ({deadly[1]:.2f}%). Check the counts: small totals are unstable."
             if deadly else "No classified fatalities, so lethality cannot be ranked."))
    other_i = int(df[D.INJ].sum() - t.injured.sum())
    other_k = int(df[D.KIL].sum() - t.killed.sum())
    st.caption(f"In person totals but not in these three groups: {max(other_i, 0):,} injured, {max(other_k, 0):,} killed.")
    for col, (field, title, fmt) in zip(st.columns(3), [("injured", "Injured", ",.0f"), ("killed", "Killed", ",.0f"),
                                                        ("lethality", "Killed / harmed (%)", ".2f")]):
        with col:
            section(title)
            part = t.dropna(subset=[field])  # no harmed people means lethality is undefined, not zero
            if part.empty:
                st.info("Undefined: no one harmed in this selection.")
            else:
                show(charts.bar(part, "user", field, False, title, fmt), 320, f"r_{field}")
    section("Monthly injuries by road user")
    monthly = df.groupby(df.crash_date.dt.to_period("M"))[[v[0] for v in D.ROAD_USERS.values()]].sum()
    fig = go.Figure([go.Scatter(x=monthly.index.astype(str), y=monthly[i], name=u, mode="lines+markers",
                                line=dict(color=USER_COLORS[u])) for u, (i, _) in D.ROAD_USERS.items()])
    show(fig.update_layout(yaxis_title="Persons injured", xaxis_type="category"), key="r_month")
    long = D.long_values(df, D.VEHICLES, "vehicle")
    section("Vehicle types: injury-crash share (%)",
            "Top 12 types by crashes. Share of involved crashes with any person injured; it does not assign fault.")
    if long.empty:
        st.info("No cleaned vehicle types in this selection.")
        return
    v = D.summarise(long.join(df[[D.INJ, D.KIL]], on="row"), "vehicle").nlargest(12, "crashes")
    show(charts.bar(v.sort_values("injury_crash_pct", ascending=False), "vehicle", "injury_crash_pct", True, "%", ".1f"),
         420, "r_vehicle")
    _table(v, {"vehicle": "Vehicle", "crashes": "Crashes", "injury_crash_pct": "Injury crashes %", "deaths": "Killed"})


def severity(df, ctx):
    header("06", "Severity and outliers", "The unusual is not the erroneous.",
           "The notebook flags unusual but possible records and keeps them. Flags were calculated on the full cleaned table, not recalculated for each filter.")
    present = {c: n for c, n in D.FLAGS.items() if c in df}
    flagged = df[list(present)].any(axis=1) if present else pd.Series(False, index=df.index)
    kpi_row([("Fatal crashes", f"{int((df[D.KIL] > 0).sum()):,}"),
             ("5+ injured", f"{int((df[D.INJ] >= 5).sum()):,}"),
             ("Maximum injured, one crash", f"{int(df[D.INJ].max()):,}"),
             ("With any row-level flag", f"{int(flagged.sum()):,}" if present else "n/a")])
    insight((f"{_share(flagged.sum(), len(df))} of selected crashes carry at least one row-level flag. " if present else
             "This file contains no row-level outlier flags. ") +
            "The injury-count Tukey flag can be very broad when most injury crashes record one injury, so compare it with the 5+ threshold.")
    left, right = st.columns(2, gap="large")
    with left:
        section("Persons injured per crash", "Log scale; every filtered crash is counted.")
        c = df[D.INJ].value_counts().sort_index().rename_axis("n").reset_index(name="crashes")
        show(charts.bar(c, "n", "crashes", False, "Crashes (log)").update_layout(yaxis_type="log", xaxis_title="Injured"), key="s_dist")
    with right:
        section("Rows per outlier rule", "Rules can overlap.")
        if present:
            f = pd.DataFrame({"rule": list(present.values()), "rows": [int(df[c].sum()) for c in present]})
            show(charts.bar(f, "rule", "rows", True, "Crashes"), key="s_flags")
        else:
            st.info("Flag columns are not available.")
    section("Unusual days", "Red points: dates the notebook flagged citywide (weekday-adjusted robust z-score). Heights reflect the filtered data.")
    if "is_outlier_day" in df:
        d = df.groupby("crash_date").agg(crashes=(D.INJ, "size"), flag=("is_outlier_day", "max"))
        flags = d[d.flag.astype(bool)]
        d = d.reindex(D.calendar_days(*ctx["dates"], ctx["weekdays"]), fill_value=0)
        fig = charts.line(d.index, d.crashes, "Crashes")
        fig.add_trace(go.Scatter(x=flags.index, y=flags.crashes, mode="markers", name="Flagged day",
                                 marker=dict(color="#E63946", size=11)))
        show(fig, key="s_days")
    else:
        st.info("The is_outlier_day column is not available.")
    section("Most severe crashes", "Sorted by killed, then injured. Top 50.")
    cols = {"crash_date": "Date", "hour": "Hour", "borough": "Borough", "on_street_name": "Street",
            D.INJ: "Injured", D.KIL: "Killed", "n_vehicles": "Vehicles", "iforest_score": "Anomaly score"}
    cols = {k: v for k, v in cols.items() if k in df}
    _table(df.nlargest(50, [D.KIL, D.INJ]).assign(crash_date=lambda x: x.crash_date.dt.date), cols)


def methodology(df, ctx):
    header("07", "Data quality and methodology", "Read the numbers with their limits.",
           "Completeness and provenance for the filtered records, plus the notebook's processing rules.")
    kpi_row([("Filtered rows", f"{len(df):,}"), ("Duplicated collision IDs", f"{int(df.collision_id.duplicated().sum()):,}"),
             ("Unknown borough", _share((df.borough == D.UNKNOWN).sum(), len(df))),
             ("Unknown hour", _share(df.hour.isna().sum(), len(df)))])
    # Derived or placeholder values are excluded; factor slots 2-5 are naturally sparse.
    cols = [c for c in D.REQUIRED + D.OPTIONAL if c in df and c not in D.BOOLS]
    miss = pd.DataFrame({"column": cols, "pct": [
        ((df[c] == D.UNKNOWN) if c == "borough" else df[c].isna()).mean() * 100 for c in cols]})
    miss = miss[miss.pct > 0].sort_values("pct", ascending=False)
    insight(f"{len(miss)} loaded columns have missing values in this selection. Empty vehicle and factor slots "
            "often just mean there was no additional vehicle or recorded factor.")
    section("Missing values after cleaning (%)")
    if miss.empty:
        st.success("No missing values in the loaded columns for this selection.")
    else:
        show(charts.bar(miss, "column", "pct", True, "% missing", ".1f"), 80 + 24 * len(miss), "q_missing")
    for col, (field, title) in zip(st.columns(2), [("borough_source", "Borough provenance"), ("street_source", "Street provenance")]):
        with col:
            section(title)
            if field in df:
                t = df[field].fillna("missing").value_counts().rename_axis("source").reset_index(name="rows")
                show(charts.bar(t, "source", "rows", True, "Crashes"), 280, f"q_{field}")
            else:
                st.info(f"{field} is not available.")
    section("Methodology, from the EDA notebook")
    st.markdown("""
- **Source:** NYC Open Data, *Motor Vehicle Collisions - Crashes* (`h9gi-nx95`), restricted to 2024 in the project extract.
- **Impossible values:** invalid times, zero or out-of-city coordinates and out-of-range ZIP codes are set to missing. Count consistency is checked.
- **Borough:** reported value first; then a 7-nearest-neighbour coordinate vote (500 m, 60% agreement); then ZIP ranges.
- **Street:** reported value first; then nearby coordinates (50 m); then the street part of `off_street_name`. In the notebook, the coordinate and address methods often disagreed where both gave an answer, so treat imputed streets with caution.
- **Factors and vehicles:** placeholders are removed and spellings normalised. Each factor or vehicle type counts once per crash.
- **Outliers:** flagged and retained. This dashboard performs no new cleaning or imputation, only typing, display labels, severity bands and aggregation.
- **Filters:** options within one filter combine with OR; different filters combine with AND; an empty selection means all.
- **Limits:** no traffic exposure or population denominator; police-reported fields can be incomplete; associations are not causes.
""")


PAGES = [("Overview", "overview", overview), ("Geography", "geography", geography), ("Time", "time", temporal),
         ("Factors", "factors", factors), ("Road users", "road-users", road_users),
         ("Severity & outliers", "severity", severity), ("Data & method", "methodology", methodology)]


def render(fn, df, ctx):
    """Single guard so no page ever receives an empty frame."""
    if df.empty:
        st.warning(NO_DATA)
        return
    fn(df, ctx)
