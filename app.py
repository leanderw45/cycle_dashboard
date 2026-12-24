from concurrent.futures import ThreadPoolExecutor
from io import StringIO

import altair as alt
import pandas as pd
import requests
import streamlit as st

GROUPS = {
    "Leading": ("Where are we heading?", {"NEWORDER": "New orders, $m", "PERMIT": "Building permits, k", "T10Y3M": "Yield spread 10Y–3M, %", "UMCSENT": "Consumer sentiment"}),
    "Coincident": ("Where are we now?", {"INDPRO": "Industrial production", "PAYEMS": "Payrolls, k", "W875RX1": "Real income, $bn"}),
    "Lagging": ("Was the turning point real?", {"UNRATE": "Unemployment, %", "ULCNFB": "Unit labour costs", "BUSLOANS": "Business loans, $bn"}),
}
PHASES = {  # (leading > 0, coincident > 0)
    (True, False): ("Recovery", "#4c8bf5", "Leading indicators turning up from a low base; slack still large; policy loose"),
    (True, True): ("Expansion", "#2e9e6b", "Broad-based growth in leading and coincident series; the gap closing; policy normalising"),
    (False, True): ("Slowdown", "#e8a33d", "Leading indicators falling while coincident series still look strong; policy restrictive"),
    (False, False): ("Contraction", "#d64545", "Breadth of decline across categories; unemployment rising; policy easing"),
}
RATES = ["T10Y3M", "UNRATE"]  # change in points, not percent
SERIES = [s for _, g in GROUPS.values() for s in g] + ["DFF", "PCEPILFE", "WALCL", "WTREGEN", "RRPONTSYD"]


def fred(series):
    r = requests.get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series}", timeout=30)
    r.raise_for_status()
    return pd.read_csv(StringIO(r.text), index_col=0, parse_dates=True, na_values=".")[series].resample("MS").last()


@st.cache_data(ttl="1h", show_spinner="Loading FRED data …")
def load():
    with ThreadPoolExecutor(5) as pool:
        return pd.concat(pool.map(fred, SERIES), axis=1)["1995":]


st.set_page_config("Business Cycle", "🧭", layout="wide")
raw = load()
d = raw.ffill()  # changes use raw, so late releases still compare full 6 or 12 months

# Score = mean 6-month change per group, each series scaled by its own volatility, 3-month average
change = (raw.pct_change(6, fill_method=None) * 100).ffill()
change[RATES] = raw[RATES].diff(6).ffill()
inflation = (raw.PCEPILFE.pct_change(12, fill_method=None) * 100).ffill()
signal = change.assign(UNRATE=-change.UNRATE, T10Y3M=d.T10Y3M)
score = pd.DataFrame({g: (signal[[*s]] / signal[[*s]].std()).mean(axis=1) for g, (_, s) in GROUPS.items()}).rolling(3).mean().dropna()
score["Phase"] = [PHASES[l > 0, c > 0][0] for l, c in zip(score.Leading, score.Coincident)]

now = score.iloc[-1]
name, color, text = PHASES[now.Leading > 0, now.Coincident > 0]
st.markdown(f"<h1 style='color:{color};padding-bottom:0'>{name}</h1>", unsafe_allow_html=True)
st.caption(f"{score.index[-1]:%B %Y} · Typical for this phase: {text}")


def tile(box, label, s, delta=None, unit="", **kw):
    value = s.iloc[-1]
    delta = s.diff(6).iloc[-1] if delta is None else delta
    box.metric(label, f"{value:,.{0 if value >= 1000 else 2}f}", f"{delta:+.2f}{unit} in 6m", chart_data=s.dropna()[-120:], border=True, **kw)


a, b, c = st.columns(3)
tile(a, "Fed funds rate, %", d.DFF, unit=" pp", delta_color="off")
tile(b, "Real Fed funds rate, % (less core PCE)", d.DFF - inflation, unit=" pp", delta_color="off")
tile(c, "Net liquidity, $tn (Fed assets – TGA – RRP)", (d.WALCL - d.WTREGEN - d.RRPONTSYD.fillna(0) * 1000) / 1e6)

x = score.rename_axis("Date").reset_index()
x["End"] = x.Date + pd.offsets.MonthBegin()
names, colors, _ = zip(*PHASES.values())
bands = alt.Chart(x).mark_rect(opacity=0.25).encode(x="Date:T", x2="End:T", color=alt.Color("Phase", scale=alt.Scale(domain=names, range=colors), legend=alt.Legend(orient="top", title=None)))
lines = alt.Chart(x.melt("Date", ["Leading", "Coincident"], "Group", "Score")).mark_line(clip=True, color="#64748b").encode(
    x=alt.X("Date:T", title=None), y=alt.Y("Score", title=None, scale=alt.Scale(domain=[-3, 3])), strokeDash=alt.StrokeDash("Group", sort=["Leading"], legend=alt.Legend(orient="top", title=None)), tooltip=["Date", "Group", alt.Tooltip("Score", format=".2f")])
st.altair_chart(bands + lines, width="stretch")

for box, (group, (question, series)) in zip(st.columns(3), GROUPS.items()):
    box.subheader(f"{group} {now[group]:+.1f}")
    box.caption(question)
    for s, label in series.items():
        tile(box, label, d[s], change[s].iloc[-1], " pp" if s in RATES else "%", delta_color="inverse" if s == "UNRATE" else "normal")
