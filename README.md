# NYC Motor Vehicle Collisions 2024: Dashboard

Multi-page Streamlit and Plotly dashboard in a Swiss minimalist style, built on the table produced by `EDA_temp.ipynb`.

**Live app:** not yet deployed. Replace this line with the `[https://….streamlit.app](https://nycdataanalysisproject-ffumscuuntoxuujvk8b2jd.streamlit.app)`

## Verification status
| Check | Status |
|---|---|
| Data layer: each filter, date range, empty result, KPI total, factor de-duplication, CSV loading, bad file (synthetic data) | Passed |
| Page code: 7 pages across normal, edge-case and empty inputs, with Streamlit and Plotly replaced by stand-ins | Passed |
| Real Streamlit runtime (`tests/test_app.py`) | **Not yet run** |
| Real data, visual rendering, maps in a browser | **Not yet run** |
| Community Cloud deployment | **Not yet done** |

## Add the data
Run the notebook to create `nyc_crashes_2024_clean.csv`, then compress it into `data/`
(GitHub rejects files over 100 MB, and `data/*.csv` is git-ignored):

    python -c "import pandas as pd; pd.read_csv('nyc_crashes_2024_clean.csv', dtype={'collision_id': str}, low_memory=False).to_csv('data/nyc_crashes_2024_clean.csv.gz', index=False)"

Without a file in `data/`, the app shows an upload box.

## Run and test
    pip install -r requirements.txt pytest
    python -m pytest -q          # includes real Streamlit tests once installed
    streamlit run app.py

## Manual check before submitting
- Open all 7 pages and all 4 map layers (map tiles need internet).
- Change each of the 8 filters; the sidebar count, KPIs, charts and maps should follow.
- Pick one date plus a combination with no matches: every page shows "No data available for the selected filters". Press **Reset filters**.
- With no filters, compare crash, injury and death totals with the notebook.

## Deploy to Streamlit Community Cloud
1. Create a GitHub repository and push this folder's contents, including `data/nyc_crashes_2024_clean.csv.gz`.
2. At https://share.streamlit.io sign in with GitHub and choose **Create app**.
3. Select the repository and branch, set the main file to `app.py`, choose Python 3.12 under advanced settings, and deploy.
4. Open the URL in a private window, repeat the manual check, and put the URL at the top of this file.

## Structure
    app.py            data loading (@st.cache_data), sidebar filters, navigation
    core/data.py      pandas only: typing, filtering, aggregation
    core/theme.py     colours, typography, Plotly template
    core/charts.py    chart and map builders
    core/views.py     the 7 pages and the empty-data guard
    tests/            data tests, Streamlit tests, synthetic fixture (not NYC data)

## Methodology notes
- The app does no new cleaning or imputation. It types columns and derives weekday, severity bands and, if absent, the notebook's intersection label.
- Filters: OR within a filter, AND between filters, empty means all. A factor or vehicle filter keeps whole crashes. A road-user filter keeps crashes where that group was harmed; crash totals still include everyone in them.
- Required columns: `collision_id`, `crash_date`, `hour`, `borough` and the eight injured/killed counts. Other columns enable their related views.
- `outlier_injured`: the saved notebook output shows both Tukey fences at 1.0, so it flags every crash with 2 or more injuries. Review this rule before presenting it as "extreme".
- Outlier flags come from the notebook's full table. The dashboard does not recompute them per filter.
