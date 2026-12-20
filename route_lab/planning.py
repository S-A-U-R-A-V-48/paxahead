"""Translate a fixed volume forecast into seat pressure, with explicit assumptions."""

import math


def seat_check(passengers, previous_seats, change_pct=0, desired=.85):
    if not (.5 <= desired <= 1 and -50 <= change_pct <= 50 and previous_seats > 0 and passengers >= 0):
        raise ValueError("Check target load, seat adjustment and counts")
    offered = max(1, round(previous_seats * (1 + change_pct / 100)))
    return dict(scenario_seats=offered, volume_per_seat=passengers / offered,
                seats_at_target=math.ceil(passengers / desired),
                above_capacity=max(0, math.ceil(passengers - offered)))
