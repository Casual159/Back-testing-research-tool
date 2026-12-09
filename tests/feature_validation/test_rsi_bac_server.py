"""
Integration check: live BAC FeatureEngine RSI(14) vs the declared definition.

The production engine code is not in this repository, so these tests run on a
snapshot captured through the BAC MCP tool `compute_features_dryrun`
(fixtures/bac_server_rsi14_snapshot.json). Refresh the snapshot after any
engine change that touches features: rerun the two dry-runs listed in the
snapshot's `runs` with verbose=true and replace `values`.
"""

import numpy as np
import pytest

from reference import diff_metrics, wilder_rsi

pytestmark = pytest.mark.bac_server

PERIOD = 14
TOL = 1e-6


def _server_values(run):
    return np.array([np.nan if v is None else v for v in run["values"]], dtype=float)


def _run(snapshot, name):
    return next(r for r in snapshot["runs"] if r["name"] == name)


def test_short_window_matches_wilder(btc_1h, bac_snapshot, metrics_log):
    run = _run(bac_snapshot, "short_window")
    close = btc_1h.close.values[: run["rows"]]
    m = diff_metrics(_server_values(run), wilder_rsi(close, PERIOD))
    metrics_log("rsi14", "BAC server 50-bar window vs reference", m, TOL)

    assert m["first_valid_actual"] == PERIOD, "server warm-up differs from declared definition"
    assert m["nan_mask_mismatches"] == 0
    assert m["max_abs"] < TOL


def test_full_window_tail_matches_wilder(btc_1h, bac_snapshot, metrics_log):
    run = _run(bac_snapshot, "full_window_tail")
    close = btc_1h.close.values[: run["rows"]]
    expected = wilder_rsi(close, PERIOD)[run["offset_in_fixture"] :]
    m = diff_metrics(_server_values(run), expected)
    metrics_log("rsi14", "BAC server 500-bar window, last 50 vs reference", m, TOL)

    assert run["n_non_nan"] == run["rows"] - PERIOD
    assert m["max_abs"] < TOL


def test_server_has_no_preload(btc_1h, bac_snapshot):
    """Pins current behaviour: the server starts RSI at the window start.

    If BAC adds a preload period, the short-window run will have a valid value
    before bar 14 or values that differ from a cold start. This test will then
    fail on purpose: update it and the snapshot together.
    """
    run = _run(bac_snapshot, "short_window")
    server = _server_values(run)
    cold_start = wilder_rsi(btc_1h.close.values[: run["rows"]], PERIOD)
    np.testing.assert_allclose(server, cold_start, atol=TOL, equal_nan=True)
