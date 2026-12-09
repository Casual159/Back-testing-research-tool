"""
Shared fixtures for feature validation.

Every comparison is recorded through the `metrics_log` fixture. At session end
the records are written as JSON (default: reports/feature_validation_metrics.json,
override with FEATURE_METRICS_PATH) and summarised in the terminal, so a small
drift shows up as a changed MAE/max long before it breaks a tolerance.
"""

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import pytest

_HERE = Path(__file__).resolve().parent
_PROJECT_ROOT = _HERE.parents[1]
for p in (str(_PROJECT_ROOT), str(_PROJECT_ROOT / "core"), str(_HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)

FIXTURES = _HERE / "fixtures"
_RECORDS: list[dict] = []


@pytest.fixture(scope="session")
def btc_1h() -> pd.DataFrame:
    """500 BTCUSDC 1h candles (2026-08-01 .. 2026-08-21) with frozen TA-Lib RSI(14)."""
    return pd.read_csv(FIXTURES / "btcusdc_1h_500.csv")


@pytest.fixture(scope="session")
def bac_snapshot() -> dict:
    return json.loads((FIXTURES / "bac_server_rsi14_snapshot.json").read_text())


@pytest.fixture
def metrics_log(request):
    def record(feature: str, comparison: str, metrics: dict, tolerance: float | None = None):
        _RECORDS.append(
            {
                "test": request.node.nodeid,
                "feature": feature,
                "comparison": comparison,
                "tolerance": tolerance,
                **metrics,
            }
        )

    return record


def pytest_terminal_summary(terminalreporter):
    if not _RECORDS:
        return
    path = Path(os.environ.get("FEATURE_METRICS_PATH", _PROJECT_ROOT / "reports" / "feature_validation_metrics.json"))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {"generated_at": datetime.now(timezone.utc).isoformat(), "records": _RECORDS},
            indent=2,
        )
    )
    tr = terminalreporter
    tr.section("feature validation metrics")
    tr.write_line(f"{'feature':8} {'comparison':42} {'n':>5} {'mae':>10} {'max_abs':>10} {'tol':>8}")
    for r in _RECORDS:
        fmt = lambda v: "-" if v is None else f"{v:.2e}"  # noqa: E731
        tr.write_line(
            f"{r['feature']:8} {r['comparison'][:42]:42} {r['n_compared']:>5} "
            f"{fmt(r['mae']):>10} {fmt(r['max_abs']):>10} {fmt(r['tolerance']):>8}"
        )
    tr.write_line(f"written to {path}")
