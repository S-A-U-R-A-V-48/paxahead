"""Use a locally trained model to score a month without supplying the next month's labels."""

import argparse
from pathlib import Path

import joblib
import pandas as pd

from . import PANEL, ROOT
from .features import build
from .measures import BASELINES
from .train import forecast_rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--as-of", default="2026-08", help="Latest observed month, YYYY-MM")
    parser.add_argument("--route", default="EWR-SFO")
    parser.add_argument("--panel", type=Path, default=PANEL)
    parser.add_argument("--horizon", type=int, choices=[1, 3, 4, 6, 12], default=1)
    args = parser.parse_args()
    path = ROOT / "models" / f"h{args.horizon}-full.joblib"
    if not path.exists():
        parser.error(f"Run python -m route_lab.train --horizon {args.horizon} first.")
    # Load only the artifact you created on this machine.
    models = joblib.load(path)
    as_of = pd.Period(args.as_of, freq="M").start_time
    if as_of < pd.Timestamp("2023-12-01"):
        parser.error("The calibration window runs through December 2023. Choose that month or later.")
    panel = pd.read_parquet(args.panel)
    history = panel[panel.route.eq(args.route.upper()) & panel.month.le(as_of)]
    if history.empty:
        parser.error("No historical service for this route.")
    frame, _ = build(history, args.horizon)
    latest = frame[frame.month.eq(as_of)].dropna(subset=list(BASELINES.values()))
    if latest.empty:
        parser.error("No eligible record for this route and month. Check service history and data coverage.")
    row = forecast_rows(models, latest).iloc[0]
    print(f"{row.route} | as of {row.month:%Y-%m} | target {row.target:%Y-%m}")
    print(f"Forecast: {row.forecast:,.0f} passengers | estimated load: {row.forecast_load:.1%}")
    print(f"Pooled 90% interval: {row.low90:,.0f} to {row.high90:,.0f} | screening flag: {row.state}")


if __name__ == "__main__":
    main()
