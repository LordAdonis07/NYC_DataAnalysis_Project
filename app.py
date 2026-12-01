import os
from functools import partial
from pathlib import Path

import streamlit as st

from core import data as D
from core.theme import inject
from core.views import PAGES, render

st.set_page_config(page_title="NYC Collisions 2024", page_icon="🟥", layout="wide")
inject()

ROOT = Path(__file__).parent / "data"
CANDIDATES = ([Path(os.environ["NYC_DATA"])] if os.environ.get("NYC_DATA") else [ROOT / "nyc_crashes_2024_clean.csv.gz", ROOT / "nyc_crashes_2024_clean.csv"])


@st.cache_data(show_spinner="Loading collision records…", max_entries=1)
def load_data(source):
    """Read the file once; filter option lists are cached with it."""
    df = D.load(source)
    options = {name: sorted(D.long_values(df, cols, "v").v.unique())
               for name, cols in (("factors", D.FACTORS), ("vehicles", D.VEHICLES))}
    return df, options


source = next((str(p) for p in CANDIDATES if p.exists()), None)
if source is None:
    source = st.file_uploader("Upload nyc_crashes_2024_clean.csv (or .csv.gz)", type=["csv", "gz"])
    if source is None:
        st.info("Cleaned dataset not found. Add it to the data/ folder, or upload it above.")
        st.stop()
try:
    df, options = load_data(source)
except Exception as exc:  # show a readable message instead of a traceback
    st.error(f"Could not load the dataset. {exc}")
    st.stop()
if df.empty:
    st.warning("The dataset has no rows with a valid crash date.")
    st.stop()

lo, hi = df.crash_date.min().date(), df.crash_date.max().date()


def reset():
    for key in [k for k in st.session_state if str(k).startswith("flt_")]:
        del st.session_state[key]


with st.sidebar:
    st.markdown("**FILTERS**")
    st.caption("An empty selection means all.")
    dates = st.date_input("Date range", (lo, hi), min_value=lo, max_value=hi, key="flt_dates")
    start, end = dates if len(dates) == 2 else (dates[0], dates[0]) if dates else (lo, hi)
    boroughs = st.multiselect("Borough", sorted(df.borough.unique()), key="flt_borough")
    weekdays = st.multiselect("Weekday", D.WEEKDAYS, key="flt_weekday")
    hours = st.slider("Hour of day", 0, 23, (0, 23), key="flt_hours")
    severity = st.multiselect("Severity", D.SEVERITY, key="flt_severity")
    users = st.multiselect("Road user harmed", list(D.ROAD_USERS), key="flt_users")
    factor = st.multiselect("Contributing factor", options["factors"], key="flt_factor")
    vehicle = st.multiselect("Vehicle type", options["vehicles"], key="flt_vehicle")
    st.button("Reset filters", on_click=reset)

filtered = D.apply_filters(df, D.Filters(start, end, tuple(boroughs), tuple(weekdays), hours,
                                         tuple(factor), tuple(vehicle), tuple(severity), tuple(users)))
st.sidebar.caption(f"{len(filtered):,} of {len(df):,} crashes selected")
ctx = {"dates": (start, end), "weekdays": tuple(weekdays), "factors": tuple(factor)}

pages = [st.Page(partial(render, fn, filtered, ctx), title=title, url_path=path, default=i == 0)
         for i, (title, path, fn) in enumerate(PAGES)]
st.navigation(pages).run()
