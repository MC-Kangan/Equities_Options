"""
Streamlit Template – Equities Options Charting (Formula‑Driven)

This version adds:
• Clearer inline comments and docstrings.
• Immediate plotting when you click **Plot** (no need to create next figure).
• Button to **Clear this figure** (removes all series from that figure).
• Lightweight performance boosts: caching, optional downsampling, and WebGL rendering for large series.

How to run
----------
1) Save as `app.py`
2) `pip install streamlit plotly pandas numpy`
3) `streamlit run app.py`

Formula cheat‑sheet
-------------------
• `vol(UNDERLYING, DELTA, TENOR_DAYS)` e.g. `vol(sx5e, 30d, 30)`
• `K(UNDERLYING, DELTA, TENOR_DAYS)` e.g. `K(sx5e, 30d, 30)`
• Functions: `ma(EXPR, WINDOW)`
• Operators: `+`, `-`, `*`, `/`

Notes
-----
• Mock underlyings: `sx5e`, `spx`, `ukx`  (case‑insensitive)
• Mock DB has columns: `date, underlying, vol, strike, delta, expiry` with 30Δ and 70Δ only.
"""

from __future__ import annotations
import re
import hashlib
from dataclasses import dataclass
from typing import Dict, Any, List, Tuple

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

# ==========================
# App Config
# ==========================

st.set_page_config(page_title="Equities Options – Formula Charting", layout="wide")
st.title("Equities Options – Formula‑Driven Charting (Template)")
st.caption("Type formulas like `vol(sx5e, 30d, 30) - vol(sx5e, 70d, 30)` or `ma(vol(sx5e, 30d, 30), 10)` and add them to figures.")

# ==========================
# Mock "Database" (deterministic)
# ==========================

SUPPORTED_UNDERLYINGS = {"sx5e", "spx", "ukx"}
SUPPORTED_DELTAS = [30, 70]


def _rng_seed(*parts: Any) -> int:
    """Create a deterministic seed from a tuple of parts."""
    h = hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()
    return int(h[:8], 16)


def _mock_date_range(start: pd.Timestamp, end: pd.Timestamp) -> pd.DatetimeIndex:
    """Business‑day date range used across the app."""
    return pd.date_range(start, end, freq="B")


@st.cache_data(show_spinner=False)
def generate_mock_df(underlying: str, start: pd.Timestamp, end: pd.Timestamp,
                     expiries: List[int]) -> pd.DataFrame:
    """Generate a deterministic fake DB table with columns:
    date, underlying, vol, strike, delta, expiry (tenor_days)

    Caching ensures repeated queries (same underlying/date/expiry set) are fast.
    """
    u = underlying.lower()
    dates = _mock_date_range(start, end)
    rows: List[Dict[str, Any]] = []

    base_map = {"sx5e": 0.19, "spx": 0.17, "ukx": 0.21}
    base = base_map.get(u, 0.2)

    for delta in SUPPORTED_DELTAS:  # only 30Δ and 70Δ in this template
        for expiry in expiries:
            seed = _rng_seed(u, delta, expiry, "row")
            rng = np.random.default_rng(seed)
            # term influences vol‑of‑vol
            term = np.clip(60 / max(expiry, 1), 0.6, 1.5)
            # equity skew: lower delta → higher vol
            skew = (50 - delta) / 1000.0
            # one noise path per (delta, expiry)
            noise = rng.normal(0, 0.002 * term, size=len(dates)).cumsum()
            vols = np.clip(base + skew + noise, 0.05, 1.0)
            # strikes roughly linked to vol level
            strikes = 100 * (1 + (vols - base) * 2) + rng.normal(0, 0.3, len(dates)).cumsum()
            for dt, v, k in zip(dates, vols, strikes):
                rows.append({
                    "date": pd.Timestamp(dt),
                    "underlying": u,
                    "vol": float(v),
                    "strike": float(k),
                    "delta": int(delta),
                    "expiry": int(expiry),
                })

    df = pd.DataFrame(rows)
    return df


# ==========================
# Query Layer (replace with real DB in production)
# ==========================

@st.cache_data(show_spinner=False)
def _query_table(underlying: str, start: pd.Timestamp, end: pd.Timestamp,
                 expiries: Tuple[int, ...]) -> pd.DataFrame:
    """Cached table fetch for given underlying and expiry set."""
    return generate_mock_df(underlying, start, end, list(expiries))


@st.cache_data(show_spinner=False)
def query_series(kind: str, underlying: str, delta: int, tenor_days: int,
                 start: pd.Timestamp, end: pd.Timestamp) -> pd.Series:
    """Return a time series for vol or strike. Cached by all inputs."""
    u = underlying.lower()
    if u not in SUPPORTED_UNDERLYINGS:
        raise ValueError(f"Unsupported underlying '{underlying}'. Try one of {sorted(SUPPORTED_UNDERLYINGS)}.")

    df = _query_table(u, start, end, (tenor_days,))
    sdf = df[(df["underlying"] == u) & (df["delta"] == int(delta)) & (df["expiry"] == int(tenor_days))]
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


def _normalize_underlying(tok: str) -> str:
    return tok.lower()


def _transform_formula(expr: str) -> str:
    """Turn `vol(sx5e, 30d, 30)` into `vol("sx5e", 30, 30)` (same for K).
    Keeps the original text for legend but safely normalizes arguments for eval.
    """
    def transform_match(m: re.Match) -> str:
        fn = m.group(1)
        inside = m.group(2)
        parts = [p.strip() for p in inside.split(",")]
        if len(parts) != 3:
            return m.group(0)
        u, d, t = parts
        if re.fullmatch(r"[A-Za-z0-9_]+", u):
            u = f'"{_normalize_underlying(u)}"'
        d = d.strip()
        if d.endswith("d"):
            d = d[:-1]
        return fn + f"({u}, {d}, {t})"

    return re.sub(r"\b(vol|K)\s*\(([^)]*)\)", transform_match, expr, flags=re.IGNORECASE)


# Cache evaluated formulas by (expr, start, end) to avoid recomputation across figures
@st.cache_data(show_spinner=False)
def eval_formula(expr: str, start: pd.Timestamp, end: pd.Timestamp) -> pd.Series:
    safe = _transform_formula(expr)

    def fn_vol(u: str, delta: int, tenor: int) -> pd.Series:
        return query_series("vol", u, int(delta), int(tenor), start, end)

    def fn_K(u: str, delta: int, tenor: int) -> pd.Series:
        return query_series("K", u, int(delta), int(tenor), start, end)

    def fn_ma(series: pd.Series, window: int) -> pd.Series:
        out = series.rolling(int(window), min_periods=1).mean()
        out.name = f"ma({series.name},{int(window)})"
        return out

    allowed: Dict[str, Any] = {
        "vol": fn_vol, "Vol": fn_vol, "VOL": fn_vol,
        "K": fn_K, "k": fn_K,
        "ma": fn_ma, "MA": fn_ma,
        # no pandas/numpy exposed intentionally for safety
    }

    try:
        result = eval(safe, {"__builtins__": {}}, allowed)  # controlled eval
    except Exception as e:
        raise ValueError(f"Failed to parse/evaluate formula: {e}\nTransformed expression: {safe}") from e

    if not isinstance(result, pd.Series):
        if np.isscalar(result):
            idx = _mock_date_range(pd.Timestamp(start), pd.Timestamp(end))
            result = pd.Series(result, index=idx)
        else:
            raise ValueError("Expression did not evaluate to a pandas Series or scalar.")

    if not result.name:
        result.name = expr
    return result


# ==========================
# Downsampling helper (optional)
# ==========================

@st.cache_data(show_spinner=False)
def maybe_downsample(s: pd.Series, max_points: int) -> pd.Series:
    """Downsample series if too dense: simple stride selection.
    Keeps index monotonic and legend intact. Cached per (name, len, max_points).
    """
    if len(s) <= max_points:
        return s
    stride = int(np.ceil(len(s) / max_points))
    return s.iloc[::stride]


# ==========================
# UI – Date Filters
# ==========================

left, right = st.columns(2)
with left:
    start_date = st.date_input("Start date", pd.Timestamp.today() - pd.Timedelta(days=180))
with right:
    end_date = st.date_input("End date", pd.Timestamp.today())

if pd.Timestamp(start_date) > pd.Timestamp(end_date):
    st.error("Start date must be on or before end date.")
    st.stop()

ctx = EvalContext(start=pd.Timestamp(start_date), end=pd.Timestamp(end_date))

# ==========================
# Figures State (each figure = {name, entries[list of {expr, series}], formula})
# ==========================

if "figs" not in st.session_state:
    st.session_state.figs = [{"name": "Figure 1", "entries": [], "formula": "vol(sx5e, 30d, 30) - vol(sx5e, 70d, 30)"}]


def render_figure(fig_idx: int, max_points: int = 2000, use_webgl: bool = True) -> None:
    """Render one figure card with controls in the requested order.
    Performance knobs:
    • max_points: simple downsampling threshold per trace.
    • use_webgl: use Scattergl (WebGL) for faster rendering of large traces.
    """
    figdef = st.session_state.figs[fig_idx]

    # Controls – Formula box → Plot → Create new figure → Clear
    key_prefix = f"fig{fig_idx}"
    figdef["formula"] = st.text_input("Formula", value=figdef.get("formula", ""), key=f"{key_prefix}_formula")

    c1, c2, c3 = st.columns([1, 1, 1])
    with c1:
        plot_clicked = st.button("▶️ Plot", key=f"{key_prefix}_plot")
    with c2:
        new_clicked = st.button("🆕 Create new figure", key=f"{key_prefix}_new")
    with c3:
        clear_clicked = st.button("🗑️ Clear this figure", key=f"{key_prefix}_clear")

    # Handle actions BEFORE building the chart so the effect shows immediately
    if plot_clicked:
        try:
            series = eval_formula(figdef["formula"], ctx.start, ctx.end)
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
        st.rerun()  # show the newly created figure controls immediately

    # Build the chart AFTER state updates
    fig = go.Figure()
    any_series = False
    for item in figdef["entries"]:
        s = item["series"].dropna()
        if s.empty:
            continue
        any_series = True
        sd = maybe_downsample(s, max_points=max_points)
        trace_cls = go.Scattergl if use_webgl else go.Scatter
        fig.add_trace(trace_cls(x=sd.index, y=sd.values, mode="lines", name=item["expr"]))

    fig.update_layout(
        title=figdef["name"], xaxis_title="Date", yaxis_title="Value",
        legend_title="Series", hovermode="x unified",
    )

    st.plotly_chart(fig, use_container_width=True)
    if not any_series:
        st.caption("(No series yet – enter a formula above and click Plot.)")


# ==========================
# Render all figure cards (chart appears under each control block)
# ==========================

st.subheader("Figures")
for i in range(len(st.session_state.figs)):
    with st.container(border=True):
        st.markdown(f"### {st.session_state.figs[i]['name']}")
        render_figure(i)

# ==========================
# Performance Tips (for future production wiring)
# ==========================

with st.expander("Performance tips & toggles (dev notes)", expanded=False):
    st.markdown(
        """
        **Implemented here**
        - `@st.cache_data` on mock table generation, table query, formula evaluation, and downsampling.
        - WebGL traces (`Scattergl`) for faster rendering of large time series.
        - Simple stride downsampling when a trace exceeds a threshold (default 2,000 points).

        **Further ideas**
        - Add a *server‑side resample* control (e.g., daily/weekly/monthly) before plotting.
        - Batch queries per underlying/tenor to avoid repeated round‑trips to the DB.
        - If you have many overlays sharing common components (e.g., the same `vol()`), memoize sub‑expressions.
        - Use `plotly_resampler` for adaptive zoom‑aware downsampling (if permitted in your environment).
        - Push heavyweight calculations (e.g., smile fitting) into a service with its own cache.
        - Persist user figures in a DB so you don’t rebuild from scratch per session.
        """
    )
