"""Real Streamlit runtime tests (needs requirements installed): every page, plus app-level filters."""
from pathlib import Path

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest

from core.views import NO_DATA, PAGES
from tests.fixture import make

ROOT = str(Path(__file__).resolve().parents[1])


@pytest.mark.parametrize("index", range(len(PAGES)))
@pytest.mark.parametrize("empty", [False, True])
def test_page(index, empty):
    script = f"""
import sys; sys.path.insert(0, {ROOT!r})
from core import data as D
from core.views import PAGES, render
from tests.fixture import make
df = D.prepare(make())
if {empty}: df = df.iloc[0:0]
render(PAGES[{index}][2], df, {{"dates": ("2024-01-01", "2024-12-31"), "weekdays": (), "factors": ()}})
"""
    at = AppTest.from_string(script, default_timeout=60).run()
    assert not at.exception
    assert any(NO_DATA in w.value for w in at.warning) == empty


def test_app_filters(tmp_path, monkeypatch):
    path = tmp_path / "t.csv"
    make().to_csv(path, index=False)
    monkeypatch.setenv("NYC_DATA", str(path))
    at = AppTest.from_file(ROOT + "/app.py", default_timeout=60).run()
    assert not at.exception
    at.multiselect(key="flt_borough").select("BRONX").run()
    assert not at.exception
    at.slider(key="flt_hours").set_value((3, 3))
    at.multiselect(key="flt_severity").select("Fatal")
    at.multiselect(key="flt_weekday").select("Monday")
    at.date_input(key="flt_dates").set_value(("2024-01-02", "2024-01-02")).run()
    assert not at.exception
    assert any(NO_DATA in w.value for w in at.warning)
