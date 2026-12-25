"""
Cor Coffee sales dashboard (Dash + Plotly), reading from the MySQL `sales2` table.

Run:    python dashboard.py        then open http://127.0.0.1:8050
Needs:  pip install dash plotly pandas numpy sqlalchemy mysql-connector-python python-dotenv
.env:   MYSQL_PASSWORD=...         (optional: MYSQL_USER, MYSQL_HOST, MYSQL_DB)
"""
import os
import time as _time

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from dash import Dash, Input, Output, ctx, dcc, html
from dash.exceptions import PreventUpdate
from dotenv import load_dotenv
from sqlalchemy import create_engine

load_dotenv()

# ---------- Design tokens (change these to restyle everything) ----------
INK, MUTED, LINE = "#1E2A26", "#66726D", "#DDE1DC"
BG, SURFACE = "#F3F4F1", "#FFFFFF"
ACCENT, ACCENT_2 = "#7A2638", "#2F5D50"
UP, DOWN = "#2F7D5B", "#C0502D"
SANS, SERIF = "Figtree, system-ui, sans-serif", "Newsreader, Georgia, serif"

# ---------- Data ----------
DRINK_CATS = ["Espresso Drinks", "Non-Espresso Drinks"]
DEFAULT_MODS = {"Regular", "To go", "Here", "Iced", "Hot", "Whole"}
MEASURES = {"net": "Net sales", "items": "Items sold", "orders": "Orders"}
GRAINS = {"day": "D", "week": "W-MON", "month": "MS"}
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri"]


def prepare(df):
    """Normalize column names and types coming out of MySQL."""
    df = df.copy()
    df.columns = df.columns.str.lower()
    for c in ("gross_sales", "discounts", "net_sales", "item_count"):
        df[c] = df[c].astype(float).fillna(0.0)
    df["sale_date"] = pd.to_datetime(df["sale_date"])
    td = pd.to_timedelta(df["sale_time"].astype(str))
    df["hour"] = td.dt.components.hours.fillna(-1).astype(int)
    df["dow"] = df["sale_date"].dt.dayofweek
    return df


def load_data():
    engine = create_engine(os.getenv("EngineInfo"))
    return prepare(pd.read_sql("SELECT * FROM sales2", engine))


_cache = {"df": None, "t": 0.0}


def get_data(ttl=600):
    """Reload from MySQL at most every `ttl` seconds, so the daily pull shows up."""
    if _cache["df"] is None or _time.time() - _cache["t"] > ttl:
        _cache["df"], _cache["t"] = load_data(), _time.time()
    return _cache["df"]


# ---------- Calculations ----------
def measure_by(df, by, measure):
    g = df.groupby(by)
    if measure == "orders":
        return g["transaction_id"].nunique()
    return g["net_sales" if measure == "net" else "item_count"].sum()


def totals(df):
    orders = df["transaction_id"].nunique()
    net = df["net_sales"].sum()
    return {"net": net, "orders": orders, "items": df["item_count"].sum(),
            "aov": net / orders if orders else 0.0, "disc": df["discounts"].abs().sum()}


def drink_builds(df):
    """Full drink configuration, e.g. 'Iced Latte + Oat + Vanilla' (units sold)."""
    d = df[df["category"].isin(DRINK_CATS)]
    if d.empty:
        return pd.Series(dtype=float)
    milk, syrup = d["milk"].fillna("Whole"), d["syrup"].fillna("NA")
    label = (d["temp"].fillna("") + " " + d["item"]).str.strip()
    label = label + np.where(milk != "Whole", " + " + milk, "")
    label = label + np.where(syrup != "NA", " + " + syrup, "")
    return d.groupby(label)["item_count"].sum()


def item_pairs(df):
    """Different items that appear in the same order."""
    d = df[["transaction_id", "item"]].drop_duplicates()
    m = d.merge(d, on="transaction_id")
    m = m[m["item_x"] < m["item_y"]]
    s = m.groupby(["item_x", "item_y"]).size()
    s.index = [f"{a} + {b}" for a, b in s.index]
    return s


def modifier_counts(df, hide_defaults):
    m = df[["modifiers_applied", "item_count"]].dropna(subset=["modifiers_applied"])
    m = m.assign(mod=m["modifiers_applied"].str.split(r",\s*", regex=True)).explode("mod")
    m["mod"] = m["mod"].str.strip()
    m = m[m["mod"] != ""]
    if hide_defaults:
        m = m[~m["mod"].isin(DEFAULT_MODS)]
    return m.groupby("mod")["item_count"].sum()


# ---------- Figures ----------
def style(fig, height=300):
    fig.update_layout(
        height=height, margin=dict(l=8, r=16, t=8, b=8), showlegend=False,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family=SANS, color=INK, size=12), hoverlabel=dict(font_family=SANS),
        xaxis=dict(showgrid=False, linecolor=LINE, zeroline=False),
        yaxis=dict(gridcolor=LINE, zeroline=False),
    )
    return fig


def empty_fig(msg="Nothing to show for this selection"):
    fig = go.Figure()
    fig.add_annotation(text=msg, showarrow=False, font=dict(color=MUTED, size=14))
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    return style(fig, 220)


def hbar(s, tmpl, color=ACCENT, top=12):
    s = s[s > 0].nlargest(top).sort_values()
    if s.empty:
        return empty_fig()
    fig = go.Figure(go.Bar(
        x=s.values, y=s.index.astype(str), orientation="h", marker_color=color,
        texttemplate=tmpl, textposition="outside", cliponaxis=False,
        hovertemplate="%{y}: " + tmpl + "<extra></extra>"))
    style(fig, max(220, 28 * len(s) + 40))
    fig.update_layout(margin=dict(l=8, r=56, t=8, b=8), xaxis=dict(visible=False),
                      yaxis=dict(showgrid=False, linecolor=LINE))
    return fig


def vbar(labels, values, measure, per_day=False):
    money = measure == "net"
    val = "$%{y:,.2f}" if money else ("%{y:,.1f}" if per_day else "%{y:,.0f}")
    fig = go.Figure(go.Bar(x=labels, y=values, marker_color=ACCENT,
                           hovertemplate="%{x}: " + val + "<extra></extra>"))
    style(fig, 260)
    fig.update_yaxes(tickprefix="$" if money else "")
    return fig


def over_time(df, measure, grain):
    s = measure_by(df, pd.Grouper(key="sale_date", freq=GRAINS[grain], closed="left", label="left"), measure)
    val = "$%{y:,.2f}" if measure == "net" else "%{y:,.0f}"
    when = {"day": "%{x|%a %b %d, %Y}", "week": "Week of %{x|%b %d, %Y}", "month": "%{x|%B %Y}"}[grain]
    fig = go.Figure(go.Bar(x=s.index, y=s.values, marker_color=ACCENT, name=MEASURES[measure],
                           hovertemplate=when + "<br>" + val + "<extra></extra>"))
    if grain == "day" and len(s) > 7:
        fig.add_trace(go.Scatter(x=s.index, y=s.rolling(7, min_periods=1).mean(), mode="lines",
                                 name="7-day average", line=dict(color=INK, width=2),
                                 hovertemplate="7-day average: " + val + "<extra></extra>"))
        fig.update_layout(showlegend=True)
    style(fig, 340)
    fig.update_layout(legend=dict(orientation="h", y=1.1, x=0))
    fig.update_yaxes(tickprefix="$" if measure == "net" else "")
    return fig


def by_hour(df, measure):
    df = df[df["hour"] >= 0]
    if df.empty:
        return empty_fig()
    s = measure_by(df, "hour", measure) / max(df["sale_date"].nunique(), 1)
    s = s.reindex(range(int(s.index.min()), int(s.index.max()) + 1), fill_value=0)
    labels = [f"{h % 12 or 12} {'AM' if h < 12 else 'PM'}" for h in s.index]
    return vbar(labels, s.values, measure, per_day=True)


def by_weekday(df, measure):
    s = measure_by(df, "dow", measure) / df.groupby("dow")["sale_date"].nunique()
    s = s.reindex(range(7)).fillna(0)
    return vbar(DAYS, s.values, measure, per_day=True)


def cumulative_syrup_sales(df, selected_syrups, start, end):
    """Running net sales for each selected syrup, restarting at the date-range start."""
    if not selected_syrups:
        return empty_fig("Select one or more syrups to compare")

    data = df[df["syrup"].isin(selected_syrups)].copy()
    dates = pd.date_range(start=start, end=end, freq="D")
    if len(dates) == 0:
        return empty_fig("Choose a valid date range")

    fig = go.Figure()
    for syrup in selected_syrups:
        daily = (data[data["syrup"] == syrup]
                 .groupby("sale_date")["net_sales"].sum()
                 .reindex(dates, fill_value=0))
        cumulative = daily.cumsum()
        fig.add_trace(go.Scatter(
            x=dates, y=cumulative, mode="lines", name=syrup,
            line=dict(width=2.5, shape="hv"),
            hovertemplate="%{x|%b %d, %Y}<br>" + syrup + ": $%{y:,.2f}<extra></extra>"
        ))
    style(fig, 360)
    fig.update_layout(showlegend=True,
                      legend=dict(orientation="h", y=1.12, x=0),
                      hovermode="x unified")
    fig.update_yaxes(title="Cumulative net sales ($)", tickprefix="$")
    return fig


# ---------- Rendering (pure function, easy to test) ----------
def money(v):
    return f"${v:,.0f}"


def kpi_cards(c, p, span):
    def delta(key, neutral=False):
        if not p or not p[key]:
            return html.Span("No prior period", className="delta")
        pct = (c[key] - p[key]) / p[key] * 100
        if round(pct) == 0:
            return html.Span(f"No change vs previous {span} days", className="delta")
        cls = "neutral" if neutral else ("up" if pct > 0 else "down")
        return html.Span(f"{'▲' if pct > 0 else '▼'} {abs(pct):.0f}% vs previous {span} days",
                         className=f"delta {cls}")

    spec = [("Net sales", money(c["net"]), "net", False),
            ("Orders", f"{c['orders']:,}", "orders", False),
            ("Items sold", f"{c['items']:,.0f}", "items", False),
            ("Average order", f"${c['aov']:,.2f}", "aov", False),
            ("Discounts given", money(c["disc"]), "disc", True)]
    return [html.Div([html.Div(label, className="k-label"), html.Div(value, className="k-value"),
                      delta(key, neutral)], className="kpi") for label, value, key, neutral in spec]


def render(df, start, end, cats, measure, grain, hide_defaults, selected_syrups):
    start = pd.Timestamp(start) if start else df["sale_date"].min()
    end = pd.Timestamp(end) if end else df["sale_date"].max()
    base = df[df["category"].isin(cats)] if cats else df
    cur = base[(base["sale_date"] >= start) & (base["sale_date"] <= end)]
    span = (end - start).days + 1
    prev = base[(base["sale_date"] >= start - pd.Timedelta(days=span)) & (base["sale_date"] < start)]
    kpis = kpi_cards(totals(cur), totals(prev) if not prev.empty else None, span)

    if cur.empty:
        return (kpis, "No sales in this range", *[empty_fig("No sales in this range")] * len(GRAPHS))

    fmt = "$,.0f" if measure == "net" else ",.0f"
    drinks = cur[cur["category"].isin(DRINK_CATS)]
    syrups = cur[cur["syrup"].notna() & (cur["syrup"] != "NA")]
    summary = f"{start:%b %d, %Y} to {end:%b %d, %Y}  |  {cur['transaction_id'].nunique():,} orders"
    return (
        kpis, summary,
        over_time(cur, measure, grain),
        by_hour(cur, measure),
        by_weekday(cur, measure),
        hbar(measure_by(cur, "item", measure), f"%{{x:{fmt}}}"),
        hbar(measure_by(cur, "category", measure), f"%{{x:{fmt}}}", ACCENT_2),
        hbar(drink_builds(cur), "%{x:,.0f}"),
        hbar(item_pairs(cur), "%{x:,.0f}", ACCENT_2),
        hbar(modifier_counts(cur, hide_defaults), "%{x:,.0f}"),
        hbar(syrups.groupby("syrup")["item_count"].sum(), "%{x:,.0f}", ACCENT_2),
        hbar(drinks.groupby("milk")["item_count"].sum(), "%{x:,.0f}"),
        cumulative_syrup_sales(cur, selected_syrups, start, end),
    )


# ---------- Layout ----------
GRAPHS = ["g_time", "g_hour", "g_dow", "g_items", "g_cat", "g_builds",
          "g_pairs", "g_mods", "g_syrup", "g_milk", "g_syrup_cumulative"]


def card(title, note, graph_id, wide=False, extra=None):
    return html.Div([html.H3(title), html.P(note, className="note"), extra,
                     dcc.Graph(id=graph_id, config={"displayModeBar": False})],
                    className="card wide" if wide else "card")


def section(title, *cards):
    return html.Section([html.H2(title), html.Div(list(cards), className="grid")])


def control(label, child, cls="ctl"):
    return html.Div([html.Div(label, className="t"), child], className=cls)


def serve_layout():
    df = get_data()
    first, last = df["sale_date"].min(), df["sale_date"].max()
    last_time = str(df[df["sale_date"] == df["sale_date"].max()]['sale_time'].max())
    last_time = last_time[-8:]
    start = max(first, last - pd.Timedelta(days=29))
    radio = dict(labelStyle={"display": "inline-block", "marginRight": "14px"},
                 inputStyle={"marginRight": "6px"})
    presets = [("p7", "Last 7 days"), ("p30", "Last 30 days"), ("p90", "Last 90 days"),
               ("pytd", "Year to date"), ("pall", "All time")]
    controls = html.Div([
        control("Dates", dcc.DatePickerRange(
            id="dates", start_date=start.date(), end_date=last.date(),
            min_date_allowed=first.date(), max_date_allowed=last.date(),
            display_format="MMM D, YYYY")),
        html.Div([html.Button(label, id=i, n_clicks=0) for i, label in presets], className="presets"),
        control("Measure", dcc.RadioItems(
            id="measure", value="net", options=[{"label": v, "value": k} for k, v in MEASURES.items()], **radio)),
        control("Group time by", dcc.RadioItems(
            id="grain", value="day", options=[{"label": k.capitalize(), "value": k} for k in GRAINS], **radio)),
        control("Categories", dcc.Dropdown(
            id="cats", multi=True, placeholder="All categories",
            options=sorted(df["category"].dropna().unique())), "ctl wide"),
    ], className="controls")

    syrup_options = sorted(df["syrup"].dropna().loc[
        lambda s: s.astype(str).str.strip().ne("") & s.astype(str).str.upper().ne("NA")
    ].astype(str).unique())
    syrup_select = dcc.Dropdown(
        id="selected_syrups", multi=True, options=syrup_options,
        value=syrup_options[:5], placeholder="Select syrups to compare")

    hide = dcc.Checklist(id="hide_defaults", value=["hide"], inputStyle={"marginRight": "6px"},
                         options=[{"label": "Hide defaults (Regular, To go, Here, Iced, Hot, Whole)", "value": "hide"}])
    return html.Div([
        html.Header([html.H1("Cor Coffee sales"),
                     html.P(f"Data through {last:%B %d, %Y}", className="sub"),
                     html.P(f"Last updated {last_time}", className="sub")]),
        controls,
        html.P(id="summary", className="sub"),
        html.Div(id="kpis", className="kpis"),
        section("When people buy",
                card("Sales over time", "Gaps are days with no sales. The line is a 7-day average (daily view).", "g_time", wide=True),
                card("By hour of day", "Average per open day in the selected range.", "g_hour"),
                card("By day of week", "Average per open day in the selected range.", "g_dow")),
        section("What they order",
                card("Top items", "Ranked by the selected measure.", "g_items"),
                card("Categories", "Ranked by the selected measure.", "g_cat"),
                card("Most common drink builds", "Drink, temperature, non-standard milk, and syrup. Units sold.", "g_builds"),
                card("Often ordered together", "Different items in the same order. Number of orders.", "g_pairs")),
        section("How they customize it",
                card("Top modifiers", "Units sold with each modifier.", "g_mods", extra=hide),
                card("Syrups", "Units sold with each syrup.", "g_syrup"),
                card("Milk choices", "Drinks only. Units sold.", "g_milk"),
                card("Cumulative syrup sales", "Running net sales ($) for each syrup, starting at zero on the selected start date. Choose syrups below.",
                     "g_syrup_cumulative", wide=True,
                     extra=control("Compare syrups", syrup_select, "ctl wide"))),
    ], className="page")


# ---------- App ----------
CSS = f""":root{{--bg:{BG};--surface:{SURFACE};--ink:{INK};--muted:{MUTED};--line:{LINE};
--accent:{ACCENT};--up:{UP};--down:{DOWN};--sans:{SANS};--serif:{SERIF}}}""" + """
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font-family:var(--sans);line-height:1.45}
.page{max-width:1240px;margin:0 auto;padding:28px 24px 64px}
h1,h2,.k-value{font-family:var(--serif);font-weight:500}
h1{font-size:42px;margin:0;letter-spacing:-.01em}
.sub{color:var(--muted);margin:4px 0 0}
.controls{display:flex;flex-wrap:wrap;gap:18px 28px;align-items:flex-end;margin:24px 0 16px;
  padding:16px 0;border-top:1px solid var(--line);border-bottom:1px solid var(--line)}
.ctl{min-width:190px}.ctl.wide{min-width:300px;flex:1}
.ctl .t{font-size:13px;color:var(--muted);margin-bottom:6px}
.presets{display:flex;gap:8px;flex-wrap:wrap}
.presets button{font:inherit;font-size:14px;background:var(--surface);color:var(--ink);
  border:1px solid var(--line);border-radius:6px;padding:7px 12px;cursor:pointer}
.presets button:hover{border-color:var(--accent)}
.presets button:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:20px;margin:18px 0 8px}
.k-label{color:var(--muted);font-size:14px}
.k-value{font-size:40px;line-height:1.15}
.delta{font-size:13px;color:var(--muted)}.delta.up{color:var(--up)}.delta.down{color:var(--down)}
section h2{font-size:28px;margin:44px 0 14px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(340px,1fr));gap:16px}
.card{background:var(--surface);border:1px solid var(--line);border-radius:6px;padding:16px 18px}
.card.wide{grid-column:1/-1}
.card h3{font-size:16px;font-weight:600;margin:0}
.note{color:var(--muted);font-size:13px;margin:2px 0 8px}
"""

INDEX = """<!DOCTYPE html>
<html lang="en"><head>{%metas%}<title>{%title%}</title>{%favicon%}{%css%}
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Figtree:wght@400;600&family=Newsreader:wght@400;500&display=swap" rel="stylesheet">
<style>__CSS__</style></head>
<body>{%app_entry%}<footer>{%config%}{%scripts%}{%renderer%}</footer></body></html>""".replace("__CSS__", CSS)

app = Dash(__name__, title="Cor Coffee sales")
app.index_string = INDEX
app.layout = serve_layout  # a function, so a page reload picks up fresh data
server = app.server  # for deployment (gunicorn dashboard:server)


@app.callback(
    Output("dates", "start_date"), Output("dates", "end_date"),
    Input("p7", "n_clicks"), Input("p30", "n_clicks"), Input("p90", "n_clicks"),
    Input("pytd", "n_clicks"), Input("pall", "n_clicks"),
    prevent_initial_call=True)
def preset(*_):
    df = get_data()
    first, end = df["sale_date"].min(), df["sale_date"].max()
    days = {"p7": 7, "p30": 30, "p90": 90}
    if ctx.triggered_id in days:
        start = end - pd.Timedelta(days=days[ctx.triggered_id] - 1)
    elif ctx.triggered_id == "pytd":
        start = end.replace(month=1, day=1)
    elif ctx.triggered_id == "pall":
        start = first
    else:
        raise PreventUpdate
    return max(start, first).date().isoformat(), end.date().isoformat()


@app.callback(
    Output("kpis", "children"), Output("summary", "children"),
    *[Output(g, "figure") for g in GRAPHS],
    Input("dates", "start_date"), Input("dates", "end_date"), Input("cats", "value"),
    Input("measure", "value"), Input("grain", "value"), Input("hide_defaults", "value"),
    Input("selected_syrups", "value"))
def update(start, end, cats, measure, grain, hide, selected_syrups):
    return render(get_data(), start, end, cats, measure, grain, bool(hide), selected_syrups)


if __name__ == "__main__":
    app.run(debug=True)