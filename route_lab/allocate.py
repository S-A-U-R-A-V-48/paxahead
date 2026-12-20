"""Allocate a hypothetical pool of extra seats across routes leaving one airport."""

import argparse

import numpy as np
from scipy.optimize import linprog

from . import REPORT
from .measures import load_results


def allocate(frame, budget, limit=.85):
    if frame.empty or budget < 0 or not .5 <= limit <= 1:
        raise ValueError("Choose a covered airport-month, a nonnegative budget and a valid load target.")
    result = frame[["route", "forecast", "seats"]].reset_index(drop=True).copy()
    extra = (np.ceil(result.forecast / limit) - result.seats).clip(lower=0).astype(int)
    # The decision variable is individual seats. Cap gains at the target for each route.
    # Favor a seat on the more crowded route when available seats cannot cover every gap.
    pressure = (result.forecast / result.seats).to_numpy()
    solution = linprog(-pressure, A_ub=np.ones((1, len(result))), b_ub=[budget],
                       bounds=list(zip(np.zeros(len(result)), extra)), method="highs")
    if not solution.success:
        raise RuntimeError(solution.message)
    result["gap_to_target"] = extra
    result["added_seats"] = np.rint(solution.x).astype(int)
    result["scenario_ratio"] = result.forecast / (result.seats + result.added_seats)
    return result.sort_values("added_seats", ascending=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin", default="EWR")
    parser.add_argument("--month", default="2025-07")
    parser.add_argument("--seats", type=int, default=1500)
    args = parser.parse_args()
    rows = load_results(REPORT)
    selection = rows.route.str.startswith(args.origin.upper() + "-") & rows.target.dt.strftime("%Y-%m").eq(args.month)
    result = allocate(rows[selection], args.seats)
    print(result.round(3).head(12).to_string(index=False))
    print(f"Allocated {result.added_seats.sum():,} of {args.seats:,} hypothetical seats.")
    print("Seat-level illustration only. Aircraft, slots, return flights, fares and costs are unconstrained.")
