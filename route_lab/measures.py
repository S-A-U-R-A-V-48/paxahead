"""A small shared scoring contract for the CLI, API and dashboard."""

import numpy as np
import pandas as pd

BASELINES = {"Last month": "passengers", "Same month last year": "seasonal",
             "12-month average": "passengers_avg12"}


def utilization(value):
    return np.select([value < .70, value > .85], ["Low", "High"], default="Moderate")


def scores(actual, predicted):
    y, p = np.asarray(actual, float), np.asarray(predicted, float)
    if y.shape != p.shape or y.size == 0 or not (np.isfinite(y).all() and np.isfinite(p).all()):
        raise ValueError("Scores require matched, finite observations")
    diff = y - p
    total = np.abs(y).sum()
    variation = np.square(y - y.mean()).sum()
    return dict(n=len(y), wmape=100 * np.abs(diff).sum() / total if total else np.nan,
                mae=np.abs(diff).mean(), rmse=np.sqrt(np.square(diff).mean()),
                r2=1 - np.square(diff).sum() / variation if variation else np.nan)


def load_results(folder):
    return pd.read_csv(folder / "backtest.csv.gz", parse_dates=["month", "target"])
