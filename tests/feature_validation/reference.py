"""
Reference implementations for feature validation.

Each function here is the *declared definition* of a feature: plain numpy,
no third-party indicator library, written for readability over speed. The
golden fixtures were cross-checked against TA-Lib, and the live BAC engine is
checked against these functions, so all three must agree.

RSI definition (Wilder, 1978) — matches TA-Lib RSI:
  delta[t]   = close[t] - close[t-1]
  gain[t]    = max(delta[t], 0);  loss[t] = max(-delta[t], 0)
  seed       = simple mean of gain/loss over deltas 1..period   (bar index = period)
  smoothing  = avg[t] = (avg[t-1] * (period - 1) + x[t]) / period   (alpha = 1/period)
  RSI        = 100 - 100 / (1 + avg_gain / avg_loss)
Warm-up: the first `period` bars are NaN; the first valid value is at index `period`.
Edge cases (declared, mirrors TA-Lib >= 0.6):
  avg_gain == 0 and avg_loss == 0  -> 50   (flat market, no information)
  avg_loss == 0, avg_gain > 0       -> 100
  avg_gain == 0, avg_loss > 0       -> 0
NaN in the input is rejected (ValueError). TA-Lib silently returns 50 after a
NaN, which would hide a data-quality bug, so the pipeline must clean OHLCV
before features are computed.
"""

from __future__ import annotations

import numpy as np


def wilder_rsi(close, period: int = 14) -> np.ndarray:
    x = np.asarray(close, dtype=float)
    if period < 2:
        raise ValueError("period must be >= 2")
    if np.isnan(x).any():
        raise ValueError("close contains NaN; clean OHLCV before computing features")

    out = np.full(x.shape, np.nan)
    if len(x) <= period:
        return out

    delta = np.diff(x)
    gain = np.clip(delta, 0, None)
    loss = np.clip(-delta, 0, None)

    avg_gain = gain[:period].mean()
    avg_loss = loss[:period].mean()
    out[period] = _rsi_from_averages(avg_gain, avg_loss)

    for t in range(period + 1, len(x)):
        avg_gain = (avg_gain * (period - 1) + gain[t - 1]) / period
        avg_loss = (avg_loss * (period - 1) + loss[t - 1]) / period
        out[t] = _rsi_from_averages(avg_gain, avg_loss)
    return out


def _rsi_from_averages(avg_gain: float, avg_loss: float) -> float:
    if avg_loss == 0.0:
        return 50.0 if avg_gain == 0.0 else 100.0
    return 100.0 - 100.0 / (1.0 + avg_gain / avg_loss)


def diff_metrics(actual, expected) -> dict:
    """Deviation metrics over bars where both series are valid.

    Also reports NaN-mask mismatches, because a shifted warm-up is a bug even
    when the overlapping values agree.
    """
    a = np.asarray(actual, dtype=float)
    e = np.asarray(expected, dtype=float)
    if a.shape != e.shape:
        raise ValueError(f"shape mismatch: {a.shape} vs {e.shape}")
    both = ~np.isnan(a) & ~np.isnan(e)
    d = np.abs(a[both] - e[both])
    return {
        "n_compared": int(both.sum()),
        "nan_mask_mismatches": int((np.isnan(a) != np.isnan(e)).sum()),
        "first_valid_actual": _first_valid(a),
        "first_valid_expected": _first_valid(e),
        "mae": float(d.mean()) if d.size else None,
        "rmse": float(np.sqrt((d**2).mean())) if d.size else None,
        "max_abs": float(d.max()) if d.size else None,
        "max_abs_at": int(np.flatnonzero(both)[d.argmax()]) if d.size else None,
    }


def _first_valid(x: np.ndarray):
    idx = np.flatnonzero(~np.isnan(x))
    return int(idx[0]) if idx.size else None
