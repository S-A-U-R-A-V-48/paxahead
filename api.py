"""Small read-only API over the same snapshot as the dashboard."""

from functools import lru_cache

from fastapi import FastAPI, HTTPException, Query

from route_lab import REPORT
from route_lab.measures import load_results
from route_lab.planning import seat_check

app = FastAPI(title="United Route Lab", version="1.0", description="Historical forecasts on BTS T-100 data.")


@lru_cache(maxsize=1)
def snapshot():
    return load_results(REPORT)


@app.get("/health")
def health():
    return {"status": "ok", "observations": len(snapshot())}


@app.get("/routes")
def routes():
    return sorted(snapshot().route.unique())


@app.get("/forecast/{route}")
def forecast(route: str, month: str = Query(pattern=r"^\d{4}-(0[1-9]|1[0-2])$"),
             change_pct: float = Query(0, ge=-50, le=50)):
    frame = snapshot()
    match = frame[frame.route.eq(route.upper()) & frame.target.dt.strftime("%Y-%m").eq(month)]
    if match.empty:
        raise HTTPException(404, "No eligible route-month. See /routes and the evaluation window.")
    row = match.iloc[0]
    return {"route": row.route, "target": month, "last_observed": row.month.strftime("%Y-%m"),
            "forecast": round(row.forecast), "actual": int(row.actual),
            "load_forecast": round(row.forecast_load, 4), "state": row.state,
            "scenario": seat_check(row.forecast, row.seats, change_pct)}
