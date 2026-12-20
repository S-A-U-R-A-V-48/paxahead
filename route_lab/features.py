"""Features are indexed by the last completed month. Labels live on a separate clock."""

import numpy as np
import pandas as pd

CATEGORIES = ["origin", "dest", "route", "from_market", "to_market"]
HISTORY = ["passengers", "seats", "flights", "load", "completion", "unused"]
LOCAL = ["scheduled", "distance", "aircraft", "pax_per_flight", "seats_per_flight"]
COMPETITION = ["other_passengers", "other_seats", "other_flights", "rival_count", "seat_share", "hhi"]
NETWORK = ["origin_seats", "dest_seats", "origin_carriers", "dest_carriers",
           "origin_metro_share", "dest_metro_share"]


def shifted(frame, fields, offset):
    """For a missing April, May's one-month lag must stay missing, even if March exists."""
    keys = pd.MultiIndex.from_arrays([frame.route, frame.month + pd.DateOffset(months=offset)])
    values = frame.set_index(["route", "month"])[fields].reindex(keys)
    return values.set_axis(frame.index)


def build(panel, horizon=1):
    if horizon not in (1, 3, 4, 6, 12):
        raise ValueError("Supported forecast horizons are 1, 3, 4, 6 and 12 months")
    x = panel.sort_values(["route", "month"]).reset_index(drop=True).copy()
    if x.duplicated(["route", "month"]).any() or not x.month.dt.is_month_start.all():
        raise ValueError("Expected one row per direction and month, dated on the first")
    x["months_seen"] = x.groupby("route").cumcount() + 1
    x["completion"] = x.flights / x.scheduled.replace(0, np.nan)
    x["unused"] = x.seats - x.passengers
    x["pax_per_flight"] = x.passengers / x.flights
    x["seats_per_flight"] = x.seats / x.flights
    x["target"] = x.month + pd.DateOffset(months=horizon)
    angle = 2 * np.pi * x.target.dt.month / 12
    x["sin_month"], x["cos_month"] = np.sin(angle), np.cos(angle)
    x["month_index"] = (x.target.dt.year - 2015) * 12 + x.target.dt.month
    x["summer"] = x.target.dt.month.isin([6, 7, 8]).astype(int)
    x["holidays"] = x.target.dt.month.isin([11, 12]).astype(int)
    time = ["sin_month", "cos_month", "month_index", "summer", "holidays", "months_seen"]

    # Reindex by calendar key instead of shifting row numbers on seasonal routes.
    lags = [x[HISTORY]] + [shifted(x, HISTORY, -k) for k in range(1, 13)]
    derived = {}
    for field in HISTORY:
        values = pd.concat([lag[field] for lag in lags], axis=1)
        for k in (1, 2, 3, 6, 9, 12):
            derived[f"{field}_lag{k}"] = values.iloc[:, k]
        for k in (3, 6, 12):
            block = values.iloc[:, :k]
            derived[f"{field}_avg{k}"] = block.mean(axis=1, skipna=False)
            derived[f"{field}_std{k}"] = block.std(axis=1, skipna=False)
    for field in ("passengers", "seats", "flights"):
        derived[field + "_yoy"] = x[field] / lags[12][field].replace(0, np.nan) - 1
    x = pd.concat([x, pd.DataFrame(derived)], axis=1)
    demand = time + ["passengers"] + [f for f in derived if f.startswith("passengers_")]
    capacity = time + HISTORY + LOCAL + list(derived)
    groups = {"history": demand, "capacity": capacity,
              "competition": capacity + COMPETITION,
              "full": capacity + COMPETITION + NETWORK}

    # The seasonal forecast refers to the TARGET last year, e.g. May 2024 for May 2025.
    x["seasonal"] = lags[12 - horizon].passengers
    labels = shifted(x, ["passengers", "load"], horizon)
    x[["actual", "actual_load"]] = labels.to_numpy()
    return x[x.months_seen >= 24].reset_index(drop=True), groups
