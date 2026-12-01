"""Swiss-minimal visual system: CSS, Plotly template, small UI components."""
from html import escape

import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

BG, INK, RED, GREY, RULE = "#F5F4EF", "#171717", "#E63946", "#858585", "#D8D6CD"
FONT = "Inter, Helvetica Neue, Helvetica, Arial, sans-serif"
SCALE = [[0, "#E4E2DA"], [0.5, "#E63946"], [1, "#4A0A10"]]
USER_COLORS = {"Pedestrians": RED, "Cyclists": INK, "Motorists": GREY}

pio.templates["swiss"] = go.layout.Template(layout=dict(
    font=dict(family=FONT, color=INK, size=12), paper_bgcolor=BG, plot_bgcolor=BG,
    colorway=[INK, RED, GREY, "#BDBBB2"],
    margin=dict(l=8, r=8, t=24, b=8), hoverlabel=dict(bgcolor=INK, font=dict(color=BG, family=FONT)),
    xaxis=dict(showgrid=False, linecolor=INK, ticks="outside", tickcolor=INK, automargin=True, zeroline=False),
    yaxis=dict(gridcolor=RULE, zeroline=False, automargin=True),
    legend=dict(orientation="h", y=1.12, x=0, title_text=""), bargap=0.28))

CSS = f"""<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;700;800&display=swap');
html, body, .stApp, .stApp p, .stApp label, .stApp input, .stApp button, h1, h2, h3 {{font-family:{FONT};}}
.stApp {{background:{BG}; color:{INK};}}
header[data-testid="stHeader"] {{background:transparent;}}
.block-container {{padding:3.5rem 3rem 5rem; max-width:1440px;}}
section[data-testid="stSidebar"] {{border-right:1px solid {INK};}}
.eyebrow {{border-top:6px solid {INK}; padding-top:.7rem; font-size:.72rem; font-weight:700; letter-spacing:.16em; text-transform:uppercase;}}
.eyebrow b {{color:{RED};}}
.title {{font-size:clamp(2rem,4.5vw,3.6rem); font-weight:800; letter-spacing:-.045em; line-height:1.02; margin:1.2rem 0 .7rem;}}
.lede {{color:#555; max-width:44rem; margin-bottom:2rem; line-height:1.55;}}
.kpis {{display:grid; grid-template-columns:repeat(auto-fit,minmax(170px,1fr)); column-gap:1.5rem; margin-bottom:2rem;}}
.kpi {{border-top:1px solid {INK}; padding:.7rem 0 1.1rem;}}
.kpi span {{display:block; font-size:.68rem; letter-spacing:.12em; text-transform:uppercase; color:#666;}}
.kpi strong {{display:block; font-size:2.35rem; font-weight:700; letter-spacing:-.04em; font-variant-numeric:tabular-nums;}}
.kpi:first-child strong {{color:{RED};}}
.insight {{border-left:4px solid {RED}; padding:.2rem 0 .2rem 1rem; margin:.4rem 0 2.2rem; font-size:1.05rem; line-height:1.5; max-width:56rem;}}
.section {{border-top:1px solid {INK}; padding-top:.6rem; margin-top:1.6rem;}}
.section h3 {{font-size:1.1rem; font-weight:700; padding:0; margin:0;}}
.section p {{color:#666; font-size:.85rem; margin:.25rem 0 .5rem;}}
</style>"""


def inject():
    st.markdown(CSS, unsafe_allow_html=True)


def header(number, section, title, lede):
    st.markdown(f'<div class="eyebrow"><b>{number}</b>&ensp;{escape(section)} / NYC Motor Vehicle Collisions</div>'
                f'<div class="title">{escape(title)}</div><div class="lede">{escape(lede)}</div>',
                unsafe_allow_html=True)


def kpi_row(items):
    cells = "".join(f'<div class="kpi"><span>{escape(k)}</span><strong>{escape(v)}</strong></div>' for k, v in items)
    st.markdown(f'<div class="kpis">{cells}</div>', unsafe_allow_html=True)


def insight(text):
    st.markdown(f'<div class="insight">{escape(text)}</div>', unsafe_allow_html=True)


def section(title, note=""):
    st.markdown(f'<div class="section"><h3>{escape(title)}</h3><p>{escape(note)}</p></div>', unsafe_allow_html=True)


def show(fig, height=360, key=None):
    fig.update_layout(template="swiss", height=height)
    st.plotly_chart(fig, theme=None, key=key, config={"displaylogo": False})
