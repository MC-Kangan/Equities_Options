"""
Streamlit Template – Equities Options Charting (Formula-Driven)

What this app demonstrates
--------------------------
• Trader types formulas like:
    vol(sx5e, 30d, 30) - vol(sx5e, 70d, 30)
  or adds a function:
    ma(vol(sx5e, 30d, 30), 10)

• The app parses the formula, queries a mock database (deterministic fake data) and returns a pandas Series indexed by Datetime.

• Users can overlay multiple formulas on the same figure with legends equal to the original formula text, and create additional figures on demand.

• Mock DB schema (internal): columns = date, underlying, vol, strike, delta, expiry (tenor days). Only 30 and 70 delta are generated.

How to run
----------
1) Save this file as app.py
2) `pip install streamlit plotly pandas numpy`
3) `streamlit run app.py`

Notes
-----
• Underlyings supported in the mock: sx5e, spx, ukx (case-insensitive)
• vol(underlying, <delta>d, tenorDays)  e.g., vol(sx5e, 30d, 30)
• K(underlying, <delta>d, tenorDays)    e.g., K(sx5e, 30d, 30)
• Operations: +, -, *, /
• Functions: ma(expr, window)
• Date controls filter the returned series.
• UI sequence: For each figure → Formula box → Plot button → Create new figure button. Chart updates immediately when you click Plot. A Clear button lets you wipe a figure.
"""

from __future__ import annotations
import re
import hashlib
from dataclasses import dataclass
from typing import Dict, Any, List

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

# ==========================
# App Config
# ==========================

st.set_page_config(page_title="Equities Options – Formula Charting", layout="wide")
st.title("Equities Options – Formula-Driven Charting (Template)")
st.caption("Type formulas like `vol(sx5e, 30d, 30) - vol(sx5e, 70d, 30)` or `ma(vol(sx5e, 30d, 30), 10)` and add them to figures.")

with st.expander("Instructions / Cheat-sheet", expanded=False):
    st.markdown(
        """
        **Underlyings (mock):** `sx5e`, `spx`, `ukx`
        **Volatility:** `vol(UNDERLYING, DELTA, TENOR_DAYS)` with DELTA like `30d` → `vol(sx5e, 30d, 30)`
        **Strike:** `K(UNDERLYING, DELTA, TENOR_DAYS)` → `K(sx5e, 30d, 30)`
        **Functions:** `ma(EXPR, WINDOW)`
        **Math:** `+`, `-`, `*`, `/`

        **Examples**
        • Spread: `vol(sx5e, 30d, 30) - vol(sx5e, 70d, 30)`
        • MA overlay: `ma(vol(sx5e, 30d, 30), 10)`
        • Strike vs vol: `K(sx5e, 30d, 30) / vol(sx5e, 30d, 30)`
        """
    )

# ==========================
# Mock "Database" (DataFrame)
# ==========================

SUPPORTED_UNDERLYINGS = {"sx5e", "spx", "ukx"}
SUPPORTED_DELTAS = [30, 70]

def _rng_seed(*parts: Any) -> int:
    h = hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()
    return int(h[:8], 16)

def _mock_date_range(start: pd.Timestamp, end: pd.Timestamp) -> pd.DatetimeIndex:
    return pd.date_range(start, end, freq="B")  # business days only

def generate_mock_df(underlying: str, start: pd.Timestamp, end: pd.Timestamp,
                     expiries: List[int]) -> pd.DataFrame:
    """Create a deterministic fake DB table with columns:
    date, underlying, vol, strike, delta, expiry (tenor_days)
    For each business date × delta in {30,70} × expiry in expiries.
    """
    underlying = underlying.lower()
    dates = _mock_date_range(start, end)
    rows = []

    base_map = {"sx5e": 0.19, "spx": 0.17, "ukx": 0.21}
    base = base_map.get(underlying, 0.2)

    for delta in SUPPORTED_DELTAS:
        for expiry in expiries:
            seed = _rng_seed(underlying, delta, expiry, "row")
            rng = np.random.default_rng(seed)
            # term influences vol-of-vol
            term = np.clip(60 / max(expiry, 1), 0.6, 1.5)
            # skew: lower delta -> higher vol
            skew = (50 - delta) / 1000.0
            # create one noise path per (delta, expiry)
            noise = rng.normal(0, 0.002 * term, size=len(dates)).cumsum()
            vols = np.clip(base + skew + noise, 0.05, 1.0)
            # strike mocked around 100 with linkage to vol path
            strikes = 100 * (1 + (vols - base) * 2) + rng.normal(0, 0.3, len(dates)).cumsum()
            for dt, v, k in zip(dates, vols, strikes):
                rows.append({
                    "date": pd.Timestamp(dt),
                    "underlying": underlying,
                    "vol": float(v),
                    "strike": float(k),
                    "delta": int(delta),
                    "expiry": int(expiry),  # tenor days
                })

    df = pd.DataFrame(rows)
    return df

@st.cache_data(show_spinner=False)
def get_mock_table(underlying: str, start: pd.Timestamp, end: pd.Timestamp,
                   expiries: List[int]) -> pd.DataFrame:
    return generate_mock_df(underlying, start, end, expiries)

# ==========================
# Query Layer (replace in prod)
# ==========================

def query_series(kind: str, underlying: str, delta: int, tenor_days: int,
                 start: pd.Timestamp, end: pd.Timestamp) -> pd.Series:
    """Query the (mock) DB and return a time series with a DatetimeIndex."""
    u = underlying.lower()
    if u not in SUPPORTED_UNDERLYINGS:
        raise ValueError(f"Unsupported underlying '{underlying}'. Try one of {sorted(SUPPORTED_UNDERLYINGS)}.")

    df = get_mock_table(u, start, end, expiries=[tenor_days])
    filt = (df["underlying"] == u) & (df["delta"] == int(delta)) & (df["expiry"] == int(tenor_days))
    sdf = df.loc[filt].sort_values("date")
    if sdf.empty:
        raise ValueError("No data returned for your query (check delta/tenor/date range).")

    if kind.lower() == "vol":
        s = sdf.set_index("date")["vol"].copy()
    elif kind.lower() == "k":
        s = sdf.set_index("date")["strike"].copy()
    else:
        raise ValueError("Unknown kind; expected 'vol' or 'K'.")

    s.name = f"{kind}({u},{int(delta)}d,{int(tenor_days)})"
    return s

# ==========================
# Formula Parsing & Evaluation
# ==========================

@dataclass
class EvalContext:
    start: pd.Timestamp
    end: pd.Timestamp

def normalize_underlying(tok: str) -> str:
    return tok.lower()

def parse_and_eval(expr: str, ctx: EvalContext) -> pd.Series:
    """Supports:
    - vol(underlying, 30d, 30)
    - K(underlying, 30d, 30)
    - ma(<expr>, window)
    - + - * /
    Returns a pandas Series indexed by Datetime.
    """
    # Transform vol(u, 30d, 30) → vol("u", 30, 30) / same for K
    def transform_match(m: re.Match) -> str:
        fn = m.group(1)
        inside = m.group(2)
        parts = [p.strip() for p in inside.split(",")]
        if len(parts) != 3:
            return m.group(0)
        u, d, t = parts
        if re.fullmatch(r"[A-Za-z0-9_]+", u):
            u = f'"{normalize_underlying(u)}"'
        d = d.strip()
        if d.endswith("d"):
            d = d[:-1]
        return fn + f"({u}, {d}, {t})"

    safe = re.sub(r"\b(vol|K)\s*\(([^)]*)\)", transform_match, expr, flags=re.IGNORECASE)

    def fn_vol(u: str, delta: int, tenor: int) -> pd.Series:
        return query_series("vol", u, int(delta), int(tenor), ctx.start, ctx.end)

    def fn_K(u: str, delta: int, tenor: int) -> pd.Series:
        return query_series("K", u, int(delta), int(tenor), ctx.start, ctx.end)

    def fn_ma(series: pd.Series, window: int) -> pd.Series:
        out = series.rolling(int(window), min_periods=1).mean()
        out.name = f"ma({series.name},{int(window)})"
        return out

    allowed: Dict[str, Any] = {
        "vol": fn_vol, "Vol": fn_vol, "VOL": fn_vol,
        "K": fn_K, "k": fn_K,
        "ma": fn_ma, "MA": fn_ma,
    }

    try:
        result = eval(safe, {"__builtins__": {}}, allowed)  # controlled eval
    except Exception as e:
        raise ValueError(f"Failed to parse/evaluate formula: {e}\nTransformed expression: {safe}") from e

    if not isinstance(result, pd.Series):
        import numpy as _np
        if _np.isscalar(result):
            idx = _mock_date_range(ctx.start, ctx.end)
            result = pd.Series(result, index=idx)
        else:
            raise ValueError("Expression did not evaluate to a pandas Series or scalar.")

    if not result.name:
        result.name = expr
    return result

# ==========================
# UI – Date Filters
# ==========================

col1, col2 = st.columns([1,1])
with col1:
    start_date = st.date_input("Start date", pd.Timestamp.today() - pd.Timedelta(days=120))
with col2:
    end_date = st.date_input("End date", pd.Timestamp.today())

if pd.Timestamp(start_date) > pd.Timestamp(end_date):
    st.error("Start date must be on or before end date.")
    st.stop()

ctx = EvalContext(start=pd.Timestamp(start_date), end=pd.Timestamp(end_date))

# ==========================
# Figures State
# ==========================

if "figs" not in st.session_state:
    # Each figure has a list of (expr, series)
    st.session_state.figs = [{"name": "Figure 1", "entries": [], "formula": "vol(sx5e, 30d, 30) - vol(sx5e, 70d, 30)"}]

def render_figure(fig_idx: int):
    figdef = st.session_state.figs[fig_idx]

    # Controls per your requested order: Formula box → Plot → Create new figure → Clear figure
    k = f"formula_{fig_idx}"
    figdef["formula"] = st.text_input("Formula", value=figdef.get("formula", ""), key=k)

    c1, c2, c3 = st.columns([1,1,1])
    with c1:
        plot_clicked = st.button("▶️ Plot", key=f"plot_{fig_idx}")
    with c2:
        new_clicked = st.button("🆕 Create new figure", key=f"newfig_{fig_idx}")
    with c3:
        clear_clicked = st.button("🗑️ Clear this figure", key=f"clear_{fig_idx}")

    if plot_clicked:
        try:
            series = parse_and_eval(figdef["formula"], ctx)
            figdef["entries"].append({"expr": figdef["formula"].strip(), "series": series})
            st.toast(f"Plotted: {figdef['formula']}")
        except Exception as e:
            st.error(str(e))

    if clear_clicked:
        figdef["entries"] = []
        st.info("Figure cleared.")

    if new_clicked:
        st.session_state.figs.append({
            "name": f"Figure {len(st.session_state.figs)+1}",
            "entries": [],
            "formula": "vol(sx5e, 30d, 30)",
        })
        st.rerun()

    # Build and render chart AFTER handling buttons so Plot updates immediately
    fig = go.Figure()
    any_series = False
    for item in figdef["entries"]:
        s: pd.Series = item["series"].dropna()
        if s.empty:
            continue
        any_series = True
        fig.add_trace(go.Scatter(x=s.index, y=s.values, mode="lines", name=item["expr"]))

    fig.update_layout(
        title=figdef["name"], xaxis_title="Date", yaxis_title="Value",
        legend_title="Series", hovermode="x unified",
    )

    st.plotly_chart(fig, use_container_width=True)
    if not any_series:
        st.caption("(No series yet – enter a formula above and click Plot.)")

# ==========================
# Render all figures sequentially
# ==========================

st.subheader("Figures")
for i in range(len(st.session_state.figs)):
    with st.container(border=True):
        st.markdown(f"### {st.session_state.figs[i]['name']}")
        render_figure(i)

# Footer
st.divider()
st.caption("Template with internal mock DataFrame (date, vol, strike, delta, expiry). Replace query layer with real DB calls and extend parser as needed.")
