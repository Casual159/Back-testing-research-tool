"""
RSI(14) regression tests against the declared Wilder definition.

Primary guard: runs in CI with no network and no TA-Lib. The golden column
`rsi14_talib` in the fixture was produced by TA-Lib on the same closes and is
frozen; `reference.wilder_rsi` must reproduce it.
"""

import numpy as np
import pytest

from reference import diff_metrics, wilder_rsi

PERIOD = 14
TOL = 1e-6  # same-method comparison; float noise is ~1e-11

# Bars of history needed before a value is trusted to TOL. Measured on the
# fixture: 50 bars -> 3.4e-2, 100 -> 7.3e-4, 200 -> 2.6e-6, 250 -> 5.8e-8.
PRELOAD_BARS = 250


def test_matches_frozen_talib_golden(btc_1h, metrics_log):
    actual = wilder_rsi(btc_1h.close.values, PERIOD)
    m = diff_metrics(actual, btc_1h.rsi14_talib.values)
    metrics_log("rsi14", "reference vs frozen TA-Lib golden (500 bars)", m, TOL)

    assert m["nan_mask_mismatches"] == 0
    assert m["n_compared"] == len(btc_1h) - PERIOD
    assert m["max_abs"] < TOL


def test_matches_live_talib_when_installed(btc_1h, metrics_log):
    talib = pytest.importorskip("talib")
    actual = wilder_rsi(btc_1h.close.values, PERIOD)
    m = diff_metrics(actual, talib.RSI(btc_1h.close.values.astype(float), PERIOD))
    metrics_log("rsi14", f"reference vs live TA-Lib {talib.__version__}", m, TOL)
    assert m["nan_mask_mismatches"] == 0
    assert m["max_abs"] < TOL


def test_warmup_window(btc_1h):
    rsi = wilder_rsi(btc_1h.close.values, PERIOD)
    assert np.isnan(rsi[:PERIOD]).all(), "first `period` bars must be NaN"
    assert not np.isnan(rsi[PERIOD:]).any(), "no NaN allowed after warm-up"


def test_bounded_0_100(btc_1h):
    rsi = wilder_rsi(btc_1h.close.values, PERIOD)
    valid = rsi[~np.isnan(rsi)]
    assert ((valid >= 0) & (valid <= 100)).all()


@pytest.mark.parametrize("cut", [15, 16, 50, 137, 251, 499])
def test_causal_no_lookahead(btc_1h, cut):
    """Value at bar t must not change when future bars are removed."""
    close = btc_1h.close.values
    full = wilder_rsi(close, PERIOD)
    truncated = wilder_rsi(close[:cut], PERIOD)
    np.testing.assert_array_equal(truncated, full[:cut])


def test_window_start_changes_values_without_preload(btc_1h, metrics_log):
    """Wilder smoothing has long memory: restarting the series shifts RSI.

    Documents why the engine needs a preload period. The live BAC server
    currently computes from the requested window only (see test_rsi_bac_server).
    """
    close = btc_1h.close.values
    full = wilder_rsi(close, PERIOD)
    start = 450
    restarted = wilder_rsi(close[start:], PERIOD)
    m = diff_metrics(restarted[PERIOD:], full[start + PERIOD :])
    metrics_log("rsi14", "restart at bar 450 vs full history (no preload)", m)
    assert m["max_abs"] > 1.0, "restart effect unexpectedly small; re-check fixture"


def test_preload_converges(btc_1h, metrics_log):
    close = btc_1h.close.values
    full = wilder_rsi(close, PERIOD)
    eval_from = len(close) - 36
    start = eval_from - PRELOAD_BARS
    preloaded = wilder_rsi(close[start:], PERIOD)
    m = diff_metrics(preloaded[PRELOAD_BARS:], full[eval_from:])
    metrics_log("rsi14", f"preload {PRELOAD_BARS} bars vs full history", m, TOL)
    assert m["max_abs"] < TOL


# ---------- edge cases (declared definition) ----------


def test_flat_market_is_50():
    rsi = wilder_rsi([100.0] * 30, PERIOD)
    assert np.isnan(rsi[:PERIOD]).all()
    assert (rsi[PERIOD:] == 50.0).all()


def test_only_gains_is_100():
    rsi = wilder_rsi(np.arange(100.0, 130.0), PERIOD)
    assert (rsi[PERIOD:] == 100.0).all()


def test_only_losses_is_0():
    rsi = wilder_rsi(np.arange(130.0, 100.0, -1), PERIOD)
    assert (rsi[PERIOD:] == 0.0).all()


def test_flat_then_single_gain_jumps_to_100():
    # avg_loss stays exactly 0 -> 100, not a division error or NaN
    rsi = wilder_rsi([100.0] * 20 + [101.0] * 6, PERIOD)
    assert (rsi[PERIOD:20] == 50.0).all()
    assert (rsi[20:] == 100.0).all()


@pytest.mark.parametrize("n", [0, 1, PERIOD])
def test_too_short_is_all_nan(n):
    rsi = wilder_rsi(np.linspace(1, 2, n), PERIOD)
    assert rsi.shape == (n,)
    assert np.isnan(rsi).all()


def test_nan_input_rejected():
    close = np.linspace(100, 110, 40)
    close[20] = np.nan
    with pytest.raises(ValueError, match="NaN"):
        wilder_rsi(close, PERIOD)
