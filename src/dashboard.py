"""Build one interactive page (docs/index.html) from the summary CSVs.

Run after pipeline.py:  python src/dashboard.py
Needs internet when the page is opened, because it loads Plotly from a CDN.
"""
from pathlib import Path

import json

import pandas as pd
import plotly.graph_objects as go

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "outputs"
SLATE, GREY, RED = "#2C3E50", "#B0B8C1", "#C0392B"


def load(name: str) -> pd.DataFrame:
    df = pd.read_csv(OUT / f"{name}.csv")
    df["cents"] = (df["loss_rate_by_dollars"] * 100).round(1)
    return df


def bars(df, title, horizontal=False, average=None):
    colors = [RED if c == df["cents"].max() else (SLATE if horizontal else GREY) for c in df["cents"]]
    labels = [g[2:] if g[:1].isdigit() else g for g in df["group_name"]]
    hover = [
        f"{lab}<br>{c} cents lost per $1 lent<br>{n:,} loans"
        for lab, c, n in zip(labels, df["cents"], df["loans"])
    ]
    kw = dict(
        marker_color=colors, text=[f"{c}" for c in df["cents"]], textposition="outside",
        hovertext=hover, hoverinfo="text", cliponaxis=False,
    )
    fig = go.Figure(go.Bar(y=labels[::-1], x=df["cents"][::-1], orientation="h",
                           **{**kw, "marker_color": colors[::-1], "text": kw["text"][::-1], "hovertext": hover[::-1]})
                    if horizontal else go.Bar(x=labels, y=df["cents"], **kw))
    if average is not None and horizontal:
        fig.add_vline(x=average, line_dash="dot", line_color="#555",
                      annotation_text=f"Average {average:.1f}", annotation_position="top")
    fig.update_layout(
        title=dict(text=title, x=0, font=dict(size=15)), plot_bgcolor="white", paper_bgcolor="white",
        margin=dict(l=10, r=30, t=50, b=30), height=330, showlegend=False,
        font=dict(family="Arial, sans-serif", size=12, color="#222"),
    )
    axis = fig.update_xaxes if horizontal else fig.update_yaxes
    axis(visible=False, showgrid=False)
    (fig.update_yaxes if horizontal else fig.update_xaxes)(showgrid=False, linecolor="#ccc")
    return fig


checks = json.loads((OUT / "checks.json").read_text())
open_floor = checks["loss_rate_if_open_loans_all_fine"] * 100
term, size = load("by_term"), load("by_size")
sector = load("by_sector").sort_values("cents", ascending=False)
state = load("by_state")

lent = term["dollars_lent_millions"].sum() / 1000
lost = term["dollars_lost_millions"].sum() / 1000
overall = lost / lent * 100
short, long_ = term.iloc[0]["cents"], term.iloc[-1]["cents"]
term = term.sort_values("group_name")
size = size.sort_values("group_name")
short, long_ = term.iloc[0]["cents"], term.iloc[-1]["cents"]
ratio = round(short / long_)

f_term = bars(term, "Shorter loans lose the most")
f_size = bars(size, "Smaller loans lose more per dollar")
f_sector = bars(sector.head(8), "Construction and arts lead the sector list", horizontal=True, average=overall)

f_map = go.Figure(go.Choropleth(
    locations=state["group_name"], z=state["cents"], locationmode="USA-states",
    colorscale=[[0, "#F4F6F7"], [1, RED]], marker_line_color="white", marker_line_width=0.8,
    colorbar=dict(title="Cents lost<br>per $1", thickness=12, len=0.7),
    hovertemplate="%{location}<br>%{z} cents lost per $1 lent<extra></extra>",
))
f_map.update_geos(scope="usa", showlakes=False, bgcolor="white")
f_map.update_layout(
    title=dict(text="Where the losses sit (hover a state)", x=0, font=dict(size=15)),
    margin=dict(l=0, r=0, t=50, b=0), height=330, paper_bgcolor="white",
    font=dict(family="Arial, sans-serif", size=12, color="#222"),
)

parts = [
    f_term.to_html(full_html=False, include_plotlyjs="cdn", config={"displayModeBar": False}),
    f_size.to_html(full_html=False, include_plotlyjs=False, config={"displayModeBar": False}),
    f_sector.to_html(full_html=False, include_plotlyjs=False, config={"displayModeBar": False}),
    f_map.to_html(full_html=False, include_plotlyjs=False, config={"displayModeBar": False}),
]

page = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Which small business loans lose the most money?</title>
<style>
 body {{ font-family: Arial, sans-serif; color:#222; max-width:1100px; margin:24px auto; padding:0 16px; }}
 h1 {{ font-size:24px; line-height:1.3; margin:0 0 6px; }}
 .sub {{ color:#555; margin:0 0 18px; }}
 .kpis {{ display:flex; gap:12px; margin-bottom:12px; flex-wrap:wrap; }}
 .kpi {{ flex:1; min-width:150px; background:#F4F6F7; border-radius:6px; padding:12px 14px; }}
 .kpi b {{ display:block; font-size:26px; color:{SLATE}; }}
 .grid {{ display:grid; grid-template-columns:1fr 1fr; gap:8px 16px; }}
 @media (max-width:800px) {{ .grid {{ grid-template-columns:1fr; }} }}
 .note {{ color:#555; font-size:13px; margin-top:14px; line-height:1.5; }}
</style></head><body>
<h1>Small business loans of 7 years or less lost about {ratio} times more per dollar than loans over 10 years</h1>
<p class="sub">US government backed SBA 7(a) loans approved 2010 to 2019 that ended paid in full or written off.</p>
<div class="kpis">
 <div class="kpi"><b>${lent:,.1f}B</b>lent</div>
 <div class="kpi"><b>${lost:,.1f}B</b>written off</div>
 <div class="kpi"><b>{overall:.1f} cents</b>lost per $1 lent</div>
 <div class="kpi"><b>{int(term['loans'].sum()):,}</b>loans counted</div>
</div>
<div class="grid">{''.join('<div>'+p+'</div>' for p in parts)}</div>
<p class="note">Numbers are cents lost per dollar lent. These are gross losses, before money recovered and before the government guarantee that covers part of each loan. Loans still open are not counted: if all of them ended fine, the overall figure would be {open_floor:.1f} cents, so {overall:.1f} is the higher end. States with fewer than 200 counted loans are left off the map.
Source: SBA 7(a) loan files from data.sba.gov. Code and method: <a href="https://github.com/Iliya-Valizadeh/sba-loan-losses">github.com/Iliya-Valizadeh/sba-loan-losses</a>.</p>
</body></html>"""

(ROOT / "docs").mkdir(exist_ok=True)
(ROOT / "docs" / "index.html").write_text(page, encoding="utf-8")
print(f"wrote docs/index.html ratio={ratio} overall={overall:.1f} short={short} long={long_}")
