"""
Drift check: RSI implementations in this repository vs the declared definition.

`core.indicators.technical.TechnicalIndicators.rsi` uses a simple rolling mean
(Cutler's RSI), while the production BAC engine uses Wilder smoothing. Both are
valid indicators, but they are different ones, and this repo is no longer in
sync with production.

Marked xfail(strict=True): the suite stays green while the drift is known, and
turns red the moment someone aligns the implementation, so the marker gets
removed instead of silently lingering. The metrics are logged either way.
"""

import numpy as np
import pandas as pd
import pytest

from reference import diff_metrics, wilder_rsi

PERIOD = 14
TOL = 1e-6


@pytest.mark.xfail(strict=True, reason="repo RSI is Cutler (SMA), production BAC is Wilder")
def test_technical_indicators_rsi_matches_wilder(btc_1h, metrics_log):
    from core.indicators.technical import TechnicalIndicators

    actual = TechnicalIndicators.rsi(pd.Series(btc_1h.close.values), PERIOD).to_numpy()
    m = diff_metrics(actual, wilder_rsi(btc_1h.close.values, PERIOD))
    metrics_log("rsi14", "repo TechnicalIndicators.rsi vs reference", m, TOL)
    assert m["nan_mask_mismatches"] == 0
    assert m["max_abs"] < TOL


def test_technical_indicators_rsi_flat_market_is_nan_not_50():
    """Pins a second divergence: a flat market gives NaN (0/0), not 50."""
    from core.indicators.technical import TechnicalIndicators

    rsi = TechnicalIndicators.rsi(pd.Series([100.0] * 30), PERIOD).to_numpy()
    assert np.isnan(rsi).all()
