# heuristics_bess.py
from __future__ import annotations
from dataclasses import dataclass
from typing import List, Optional, Dict, Any
import numpy as np
import pandas as pd

# -----------------------------
# Helpers
# -----------------------------
def _ensure_datetime_index(df: pd.DataFrame, ts_col: Optional[str] = None) -> pd.DataFrame:
    """Ensure df is indexed by a DateTimeIndex. If ts_col is given, parse & set it."""
    out = df.copy()
    if isinstance(out.index, pd.DatetimeIndex):
        return out.sort_index()
    if ts_col is not None and ts_col in out.columns:
        out[ts_col] = pd.to_datetime(out[ts_col], errors="coerce", utc=True)
        out = out.set_index(ts_col)
    else:
        # Try best effort: look for a column named 'timestamp' or similar
        for c in ["ts", "time", "timestamp", "datetime", "date"]:
            if c in out.columns:
                out[c] = pd.to_datetime(out[c], errors="coerce", utc=True)
                out = out.set_index(c)
                break
    if not isinstance(out.index, pd.DatetimeIndex):
        raise ValueError("No DateTimeIndex found. Pass a timestamp column via ts_col or set a DatetimeIndex.")
    return out.sort_index()

def _zscore(s: pd.Series) -> pd.Series:
    s = s.astype(float)
    return (s - s.mean(skipna=True)) / (s.std(skipna=True) + 1e-9)

def _recent_window(df: pd.DataFrame, lookback: str = "1D") -> pd.DataFrame:
    if df.empty:
        return df
    end = df.index.max()
    start = end - pd.to_timedelta(lookback)
    return df.loc[(df.index >= start) & (df.index <= end)]

def _events_frame(rows: List[Dict[str, Any]]) -> pd.DataFrame:
    if not rows:
        return pd.DataFrame(columns=["timestamp", "metric", "value", "threshold", "severity", "note"]).set_index("timestamp")
    ev = pd.DataFrame(rows)
    ev["timestamp"] = pd.to_datetime(ev["timestamp"], utc=True)
    return ev.set_index("timestamp").sort_index()

def _score_from_rate(exceed_rate: float) -> float:
    # Map exceedance rate (0..1) into a capped risk score (0..1) with gentle nonlinearity
    return float(np.clip(1 - np.exp(-3 * exceed_rate), 0, 1))

# -----------------------------
# Heuristics
# -----------------------------

def thermal_anomaly(
    df: pd.DataFrame,
    cell_temp_diff_col: Optional[str] = None,
    cell_max_t_col: Optional[str] = None,
    cell_min_t_col: Optional[str] = None,
    hvac_out_t_col: Optional[str] = None,
    hvac_rtn_t_col: Optional[str] = None,
    ts_col: Optional[str] = None,
    delta_t_thresh_c: float = 10.0,
    hold_minutes: int = 15
) -> Dict[str, Any]:
    """
    Detect pack/cell thermal anomalies.
    - Primary: cell temperature spread (ΔT) > delta_t_thresh_c sustained for hold_minutes.
    - Secondary (if provided): HVAC ΔT inversion (return - outlet too large).
    """
    _df = _ensure_datetime_index(df, ts_col)
    rows = []

    # Build a unified series for ΔT
    candidates = []
    if cell_temp_diff_col and cell_temp_diff_col in _df.columns:
        candidates.append(_df[cell_temp_diff_col].astype(float).rename("cell_dT"))
    if (cell_max_t_col and cell_max_t_col in _df.columns and
        cell_min_t_col and cell_min_t_col in _df.columns):
        candidates.append((_df[cell_max_t_col].astype(float) - _df[cell_min_t_col].astype(float)).rename("cell_dT"))
    dT = None
    if candidates:
        dT = pd.concat(candidates, axis=1).max(axis=1)  # use the strongest signal available

    # Sustained exceedance logic
    exceed_rate = 0.0
    if dT is not None:
        sustained = (
            dT.rolling(f"{hold_minutes}T").min()  # if the min over the hold window still exceeds => sustained
            > delta_t_thresh_c
        )
        recent = _recent_window(sustained, "1D")
        exceed_rate = float(recent.mean()) if len(recent) else 0.0
        recent_dT = _recent_window(dT, "1D")
        for t, val in recent_dT[recent].items():
            rows.append(dict(timestamp=t, metric="cell_dT", value=float(val),
                             threshold=delta_t_thresh_c, severity="high",
                             note=f"ΔT>{delta_t_thresh_c}°C sustained ~{hold_minutes} min"))

    # HVAC ΔT (optional)
    if hvac_out_t_col in _df.columns if hvac_out_t_col else False and hvac_rtn_t_col in _df.columns if hvac_rtn_t_col else False:
        hvac_dT = (_df[hvac_rtn_t_col].astype(float) - _df[hvac_out_t_col].astype(float)).rename("hvac_dT")
        hvac_recent = _recent_window(hvac_dT, "1D")
        # Flag top 5% of hvac_dT as anomalous if also above 8°C (typical coarse threshold)
        if len(hvac_recent):
            thr = max(8.0, float(hvac_recent.quantile(0.95)))
            hit = hvac_recent > thr
            exceed_rate = max(exceed_rate, float(hit.mean()))
            for t, val in hvac_recent[hit].items():
                rows.append(dict(timestamp=t, metric="hvac_dT", value=float(val),
                                 threshold=thr, severity="medium",
                                 note="HVAC ΔT unusually large"))

    return {"score": _score_from_rate(exceed_rate), "events": _events_frame(rows)}


def voltage_imbalance(
    df: pd.DataFrame,
    cell_v_diff_col: str,
    ts_col: Optional[str] = None,
    threshold_mv: float = 50.0,
    min_consecutive: int = 3
) -> Dict[str, Any]:
    """
    Flag repeated cell voltage spread (ΔV) exceedances.
    ΔV is expected within tens of mV. Default threshold: 50 mV.
    """
    _df = _ensure_datetime_index(df, ts_col)
    if cell_v_diff_col not in _df.columns:
        raise ValueError(f"{cell_v_diff_col} not found.")
    dv = _df[cell_v_diff_col].astype(float)
    recent = _recent_window(dv, "1D")
    hits = recent > (threshold_mv / 1000.0)  # assume column is in Volts; convert mV->V
    # consecutive exceedances across samples
    consec = (hits != hits.shift()).cumsum()
    run_lengths = hits.groupby(consec).cumsum()
    sustained = hits & (run_lengths >= min_consecutive)
    rows = [dict(timestamp=t, metric="cell_dV", value=float(recent.loc[t]),
                 threshold=threshold_mv/1000.0, severity="high",
                 note=f"ΔV>{threshold_mv} mV for ≥{min_consecutive} samples")
            for t in recent.index[sustained]]
    return {"score": _score_from_rate(float(hits.mean())), "events": _events_frame(rows)}


def inverter_efficiency_drop(
    df: pd.DataFrame,
    ac_power_col: str,
    dc_voltage_col: str,
    dc_current_col: str,
    ts_col: Optional[str] = None,
    short_window: str = "24H",
    baseline_window: str = "7D",
    drop_pct: float = 2.0
) -> Dict[str, Any]:
    """
    Compute efficiency η = AC_power / (DC_voltage * DC_current).
    Alert if short_window median drops > drop_pct compared to baseline_window median.
    """
    _df = _ensure_datetime_index(df, ts_col)
    for c in [ac_power_col, dc_voltage_col, dc_current_col]:
        if c not in _df.columns:
            raise ValueError(f"{c} not found.")
    ac = _df[ac_power_col].astype(float).clip(lower=0)
    dc = (_df[dc_voltage_col].astype(float) * _df[dc_current_col].astype(float)).clip(lower=1e-6)
    eta = (ac / dc).replace([np.inf, -np.inf], np.nan)

    short = _recent_window(eta, short_window)
    base = _recent_window(eta, baseline_window)

    short_med = float(short.median()) if len(short) else np.nan
    base_med  = float(base.median()) if len(base) else np.nan

    rows = []
    score = 0.0
    if np.isfinite(short_med) and np.isfinite(base_med) and base_med > 0:
        rel_drop = (base_med - short_med) / base_med * 100.0
        if rel_drop > drop_pct:
            # flag last timestamp
            t = short.index.max()
            rows.append(dict(timestamp=t, metric="inverter_efficiency",
                             value=short_med, threshold=base_med*(1-drop_pct/100.0),
                             severity="medium", note=f"η drop {rel_drop:.1f}% (> {drop_pct}%)"))
            score = _score_from_rate(min(rel_drop/20.0, 1.0))  # normalize drop to (0..1)
    return {"score": score, "events": _events_frame(rows)}


def hvac_stress(
    df: pd.DataFrame,
    rtnwater_t_col: str,
    outwater_t_col: str,
    aux_power_col: Optional[str] = None,
    ts_col: Optional[str] = None,
    delta_t_thresh_c: float = 8.0,
    aux_z_thresh: float = 2.0
) -> Dict[str, Any]:
    """
    HVAC stress if (return - outlet) ΔT is high, and/or auxiliary HVAC power has high z-score.
    """
    _df = _ensure_datetime_index(df, ts_col)
    for c in [rtnwater_t_col, outwater_t_col]:
        if c not in _df.columns:
            raise ValueError(f"{c} not found.")
    dT = (_df[rtnwater_t_col].astype(float) - _df[outwater_t_col].astype(float)).rename("hvac_dT")
    recent = _recent_window(dT, "1D")
    hits_dt = recent > delta_t_thresh_c

    rows = [dict(timestamp=t, metric="hvac_dT", value=float(recent.loc[t]),
                 threshold=delta_t_thresh_c, severity="medium",
                 note="HVAC ΔT above threshold")
            for t in recent.index[hits_dt]]

    exceed_rate = float(hits_dt.mean()) if len(recent) else 0.0

    if aux_power_col and aux_power_col in _df.columns:
        aux = _df[aux_power_col].astype(float)
        z = _zscore(aux)
        z_recent = _recent_window(z, "1D")
        hits_z = z_recent > aux_z_thresh
        exceed_rate = max(exceed_rate, float(hits_z.mean()))
        for t, val in z_recent[hits_z].items():
            rows.append(dict(timestamp=t, metric="aux_power_z",
                             value=float(val), threshold=aux_z_thresh,
                             severity="low", note="Aux power unusually high"))

    return {"score": _score_from_rate(exceed_rate), "events": _events_frame(rows)}


def rte_trend(
    df: pd.DataFrame,
    energy_out_col: str,   # e.g., meter neg_ae (export to grid)
    energy_in_col: str,    # e.g., meter pos_ae (import from grid)
    ts_col: Optional[str] = None,
    window_energy: str = "24H",
    baseline_days: int = 30,
    decline_pct: float = 5.0
) -> Dict[str, Any]:
    """
    Round-trip efficiency trend using cumulative energies.
    Computes daily (window_energy) deltas and compares current to baseline average.
    """
    _df = _ensure_datetime_index(df, ts_col)
    for c in [energy_out_col, energy_in_col]:
        if c not in _df.columns:
            raise ValueError(f"{c} not found.")
    e_out = _df[energy_out_col].astype(float).diff().clip(lower=0)  # energy increments
    e_in  = _df[energy_in_col].astype(float).diff().clip(lower=0)

    # Resample to window (sum increments)
    Eo = e_out.resample(window_energy).sum(min_count=1)
    Ei = e_in.resample(window_energy).sum(min_count=1).replace(0, np.nan)

    rte = (Eo / Ei).replace([np.inf, -np.inf], np.nan)

    # Baseline = trailing baseline_days average excluding last period
    if len(rte) < 3:
        return {"score": 0.0, "events": _events_frame([])}

    current = rte.iloc[-1]
    baseline = rte.iloc[-(baseline_days+1):-1].mean()

    rows = []
    score = 0.0
    if np.isfinite(current) and np.isfinite(baseline) and baseline > 0:
        drop = (baseline - current) / baseline * 100.0
        if drop > decline_pct:
            t = rte.index[-1]
            rows.append(dict(timestamp=t, metric="RTE", value=float(current),
                             threshold=float(baseline*(1 - decline_pct/100.0)),
                             severity="medium", note=f"RTE drop {drop:.1f}% (> {decline_pct}%)"))
            score = _score_from_rate(min(drop/20.0, 1.0))
    return {"score": score, "events": _events_frame(rows)}


def alarm_hygiene(
    df: pd.DataFrame,
    err_code_cols: List[str],
    ts_col: Optional[str] = None,
    window: str = "1D",
    surge_factor: float = 2.0
) -> Dict[str, Any]:
    """
    Rising rate of alarms/fault codes across provided columns (0/1 or counts).
    Flags if today's count exceeds surge_factor * median of last 7 days.
    """
    _df = _ensure_datetime_index(df, ts_col)
    missing = [c for c in err_code_cols if c not in _df.columns]
    if missing:
        raise ValueError(f"Missing columns: {missing}")
    X = _df[err_code_cols].apply(pd.to_numeric, errors="coerce").fillna(0)
    # Convert to per-window counts (sum)
    counts = X.resample(window).sum(min_count=1).sum(axis=1)
    recent7 = counts.iloc[-8:-1]
    rows = []
    score = 0.0
    if len(recent7) >= 3:
        baseline = float(recent7.median())
        today = float(counts.iloc[-1])
        thr = max(1.0, baseline * surge_factor)
        if today > thr:
            t = counts.index[-1]
            rows.append(dict(timestamp=t, metric="alarm_count", value=today,
                             threshold=thr, severity="medium",
                             note=f"Alarm surge vs median({baseline:.1f})"))
            # Normalize: larger surges → higher score, capped
            score = _score_from_rate(min((today/thr - 1.0), 1.0))
    return {"score": score, "events": _events_frame(rows)}


def igbt_overtemp(
    df: pd.DataFrame,
    igbt_temp_col: str,
    env_temp_col: Optional[str] = None,
    ts_col: Optional[str] = None,
    abs_limit_c: float = 85.0,
    margin_c: float = 30.0
) -> Dict[str, Any]:
    """
    IGBT thermal stress via absolute limit and margin over ambient.
    """
    _df = _ensure_datetime_index(df, ts_col)
    if igbt_temp_col not in _df.columns:
        raise ValueError(f"{igbt_temp_col} not found.")
    T = _df[igbt_temp_col].astype(float)
    recent = _recent_window(T, "1D")
    hits_abs = recent > abs_limit_c

    rows = [dict(timestamp=t, metric="igbt_temp", value=float(recent.loc[t]),
                 threshold=abs_limit_c, severity="high",
                 note="IGBT temperature above absolute limit")
            for t in recent.index[hits_abs]]

    exceed_rate = float(hits_abs.mean()) if len(recent) else 0.0

    if env_temp_col and env_temp_col in _df.columns:
        dT = (T - _df[env_temp_col].astype(float)).rename("igbt_margin")
        recent_dT = _recent_window(dT, "1D")
        hits_margin = recent_dT > margin_c
        exceed_rate = max(exceed_rate, float(hits_margin.mean()))
        for t, val in recent_dT[hits_margin].items():
            rows.append(dict(timestamp=t, metric="igbt_margin", value=float(val),
                             threshold=margin_c, severity="medium",
                             note="IGBT over ambient margin"))

    return {"score": _score_from_rate(exceed_rate), "events": _events_frame(rows)}


def ac_phase_imbalance(
    df: pd.DataFrame,
    ia_col: str, ib_col: str, ic_col: str,
    ts_col: Optional[str] = None,
    max_imbalance_pct: float = 10.0
) -> Dict[str, Any]:
    """
    Simple AC current imbalance: max(|I - mean(I)|)/mean(I) > threshold%.
    """
    _df = _ensure_datetime_index(df, ts_col)
    for c in [ia_col, ib_col, ic_col]:
        if c not in _df.columns:
            raise ValueError(f"{c} not found.")
    I = _df[[ia_col, ib_col, ic_col]].astype(float)
    meanI = I.mean(axis=1).replace(0, np.nan)
    imb = (I.sub(meanI, axis=0).abs().max(axis=1) / meanI * 100.0)
    recent = _recent_window(imb, "1D")
    hits = recent > max_imbalance_pct
    rows = [dict(timestamp=t, metric="ac_imbalance_pct", value=float(recent.loc[t]),
                 threshold=max_imbalance_pct, severity="medium",
                 note="AC phase current imbalance")
            for t in recent.index[hits]]
    return {"score": _score_from_rate(float(hits.mean()) if len(recent) else 0.0), "events": _events_frame(rows)}


def humidity_high(
    df: pd.DataFrame,
    humidity_col: str,
    ts_col: Optional[str] = None,
    threshold_pct: float = 80.0
) -> Dict[str, Any]:
    """
    Container humidity exceedance.
    """
    _df = _ensure_datetime_index(df, ts_col)
    if humidity_col not in _df.columns:
        raise ValueError(f"{humidity_col} not found.")
    H = _df[humidity_col].astype(float)
    recent = _recent_window(H, "1D")
    hits = recent > threshold_pct
    rows = [dict(timestamp=t, metric="humidity_pct", value=float(recent.loc[t]),
                 threshold=threshold_pct, severity="low",
                 note="High humidity inside container")
            for t in recent.index[hits]]
    return {"score": _score_from_rate(float(hits.mean()) if len(recent) else 0.0), "events": _events_frame(rows)}


def pressure_anomaly(
    df: pd.DataFrame,
    out_pre_col: str,
    rtn_pre_col: str,
    ts_col: Optional[str] = None,
    diff_pct_thresh: float = 30.0
) -> Dict[str, Any]:
    """
    Cooling circuit pressure differential anomaly.
    Computes |out - rtn| / mean(out,rtn) > diff_pct_thresh%.
    """
    _df = _ensure_datetime_index(df, ts_col)
    for c in [out_pre_col, rtn_pre_col]:
        if c not in _df.columns:
            raise ValueError(f"{c} not found.")
    a = _df[out_pre_col].astype(float)
    b = _df[rtn_pre_col].astype(float)
    mean = (a.add(b, fill_value=np.nan)) / 2.0
    diff_pct = (a.sub(b, fill_value=np.nan).abs() / (mean.replace(0, np.nan))) * 100.0
    recent = _recent_window(diff_pct, "1D")
    hits = recent > diff_pct_thresh
    rows = [dict(timestamp=t, metric="pressure_diff_pct", value=float(recent.loc[t]),
                 threshold=diff_pct_thresh, severity="medium",
                 note="Cooling pressure differential anomaly")
            for t in recent.index[hits]]
    return {"score": _score_from_rate(float(hits.mean()) if len(recent) else 0.0), "events": _events_frame(rows)}

# -----------------------------
# Example aggregator
# -----------------------------
def aggregate_scores(scores: Dict[str, Dict[str, Any]], weights: Optional[Dict[str, float]] = None) -> float:
    """
    Weighted average of individual risk scores (0..1). Missing weights -> equal.
    """
    if not scores:
        return 0.0
    keys = list(scores.keys())
    w = np.array([weights.get(k, 1.0) if weights else 1.0 for k in keys], dtype=float)
    s = np.array([float(scores[k]["score"]) for k in keys], dtype=float)
    if w.sum() == 0:
        return float(s.mean()) if len(s) else 0.0
    return float(np.clip(np.average(s, weights=w), 0, 1))