"""Reusable Plotly figure builders. Each takes already-filtered aggregates."""
import plotly.graph_objects as go

from .theme import GREY, INK, RED, SCALE


def bar(t, x, y, horizontal=False, label=None, fmt=",.0f"):
    """Bars in ink, the maximum highlighted in red."""
    top = t[y].max()
    colors = [RED if v == top and v > 0 else INK for v in t[y]]
    cats, vals = t[x], t[y]
    fig = go.Figure(go.Bar(
        x=vals if horizontal else cats, y=cats if horizontal else vals,
        orientation="h" if horizontal else "v", marker_color=colors,
        hovertemplate=("%{y}: %{x:" if horizontal else "%{x}: %{y:") + fmt + "}<extra></extra>"))
    value_axis = dict(title_text=label or y)
    if horizontal:
        fig.update_layout(xaxis=value_axis, yaxis=dict(autorange="reversed", showgrid=False))
    else:
        fig.update_layout(yaxis=value_axis)
    return fig


def line(x, y, label):
    fig = go.Figure(go.Scatter(x=x, y=y, mode="lines", line=dict(color=INK, width=1.4),
                               hovertemplate="%{x}<br>%{y:,.0f}<extra></extra>"))
    return fig.update_layout(yaxis_title=label)


def heatmap(grid, label):
    fig = go.Figure(go.Heatmap(
        z=grid.values, x=list(grid.columns), y=list(grid.index), colorscale=SCALE, xgap=2, ygap=2,
        colorbar=dict(title=label, thickness=10),
        hovertemplate="%{y} %{x}:00<br>%{z:,.2f}<extra></extra>"))
    return fig.update_layout(xaxis=dict(title="Hour of day", dtick=1),
                             yaxis=dict(autorange="reversed", showgrid=False))


def interval(t, x, y, lo, hi, label):
    fig = go.Figure(go.Scatter(
        x=t[x], y=t[y], mode="markers", marker=dict(color=RED, size=8),
        error_y=dict(type="data", symmetric=False, array=t[hi] - t[y], arrayminus=t[y] - t[lo],
                     color=GREY, thickness=1.2),
        hovertemplate="%{x}: %{y:.2f}<extra></extra>"))
    return fig.update_layout(yaxis=dict(title=label, rangemode="tozero"), xaxis_title="Hour of day")


def _map_layout(fig, lat, lon):
    return fig.update_layout(map=dict(style="carto-positron", center=dict(lat=float(lat), lon=float(lon)), zoom=9.5),
                             margin=dict(l=0, r=0, t=0, b=0))


def density_map(cells):
    fig = go.Figure(go.Densitymap(
        lat=cells["lat"], lon=cells["lon"], z=cells["crashes"], radius=9, colorscale=SCALE,
        colorbar=dict(title="Crash<br>density", thickness=10),
        hovertemplate="%{z:,.0f} crashes in cell<extra></extra>"))
    return _map_layout(fig, cells["lat"].median(), cells["lon"].median())


def bubble_map(cells, value, label):
    """Cells as circles, area proportional to the chosen metric."""
    size = cells[value]
    fig = go.Figure(go.Scattermap(
        lat=cells["lat"], lon=cells["lon"], mode="markers",
        marker=dict(size=size, sizemode="area", sizeref=2 * max(size.max(), 1) / 26**2, sizemin=3,
                    color=RED, opacity=0.65),
        customdata=cells[["street", "crashes", "injuries", "deaths"]],
        hovertemplate="<b>%{customdata[0]}</b><br>Crashes %{customdata[1]:,}<br>"
                      "Injured %{customdata[2]:,}<br>Killed %{customdata[3]:,}<extra></extra>", name=label))
    return _map_layout(fig, cells["lat"].median(), cells["lon"].median())
