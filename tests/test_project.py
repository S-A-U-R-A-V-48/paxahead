import asyncio

import numpy as np
import pandas as pd
import pytest
import httpx

from api import app
from route_lab import PANEL, REPORT, ROOT
from route_lab.allocate import allocate
from route_lab.features import build
from route_lab.measures import load_results, scores, utilization
from route_lab.planning import seat_check
from route_lab.prepare import summarize
from route_lab.train import partitions, run


@pytest.fixture(scope="module")
def panel():
    return pd.read_parquet(PANEL)


@pytest.fixture(scope="module")
def corridor(panel):
    return panel[panel.route.eq("EWR-SFO")].copy()


def test_data_contract(panel):
    assert not panel.duplicated(["month", "route"]).any()
    assert not panel.month.dt.year.isin([2020, 2021]).any()
    assert panel.load.between(0, 1).all() and panel.seats.gt(0).all()
    assert panel.hhi.between(0, 1.000001).all()
    assert (panel.other_seats > 0).any()
    assert {"EWR-SFO", "SFO-EWR"} <= set(panel.route)


def test_competition_and_deduplication():
    records = [dict(year=2025, month=1, origin="EWR", dest="SFO", unique_carrier=c,
                    passengers=p, seats=s, departures_performed=1, departures_scheduled=1,
                    distance=2565, aircraft_type=1, origin_city_market_id=1,
                    dest_city_market_id=2, data_source="DU", **{"class": "F"})
               for c, p, s in [("UA", 80, 100), ("UA", 80, 100), ("ZZ", 40, 50)]]
    frame, counts = summarize(pd.DataFrame(records), 2025, last_month=1)
    row = frame.iloc[0]
    assert counts["duplicates"] == 1 and row.passengers == 80
    assert row.other_seats == 50 and row.seat_share == pytest.approx(2/3)
    assert row.hhi == pytest.approx(5/9)


def test_missing_month_never_becomes_an_adjacent_row(corridor):
    frame, _ = build(corridor[corridor.month.ne("2025-04-01")])
    march = frame.loc[frame.month.eq("2025-03-01")].iloc[0]
    may = frame.loc[frame.month.eq("2025-05-01")].iloc[0]
    assert np.isnan(march.actual)
    assert np.isnan(may.passengers_lag1) and np.isnan(may.passengers_avg3)
    assert may.passengers_lag2 == march.passengers


def test_future_passengers_change_label_only(corridor):
    before, groups = build(corridor)
    modified = corridor.copy()
    modified.loc[modified.month.eq("2025-07-01"), "passengers"] += 10
    after, _ = build(modified)
    i = before.month.eq("2025-06-01")
    pd.testing.assert_frame_equal(before.loc[i, groups["full"]], after.loc[i, groups["full"]])
    assert (after.loc[i, "actual"] - before.loc[i, "actual"]).item() == 10


def test_split_and_seasonal_clock(corridor):
    frame, _ = build(corridor)
    parts = partitions(frame)
    assert parts["train"].target.max() == pd.Timestamp("2022-12-01")
    assert parts["validation"].target.min() == pd.Timestamp("2023-01-01")
    assert parts["test"].target.min() == pd.Timestamp("2024-01-01")
    assert parts["extension"].target.min() == pd.Timestamp("2026-03-01")
    june = frame[frame.month.eq("2025-06-01")].iloc[0]
    assert june.seasonal == corridor[corridor.month.eq("2024-07-01")].passengers.item()
    assert june.actual == 67817


def test_errors_and_thresholds():
    assert scores([50, 150], [40, 140])["wmape"] == 10
    assert utilization(np.array([.69, .70, .85, .86])).tolist() == ["Low", "Moderate", "Moderate", "High"]
    with pytest.raises(ValueError):
        scores([0], [])


def test_seat_scenario_is_explicit():
    assert seat_check(102, 100)["above_capacity"] == 2
    assert seat_check(102, 100, 20)["scenario_seats"] == 120
    assert seat_check(102, 100, 20)["seats_at_target"] == 120


def test_optimizer_respects_limits():
    frame = pd.DataFrame({"route": ["EWR-SFO", "EWR-LAX"], "seats": [100, 100], "forecast": [98, 92]})
    result = allocate(frame, 20)
    assert result.added_seats.sum() == 20
    assert (result.added_seats <= result.gap_to_target).all()
    assert allocate(frame, 0).added_seats.sum() == 0


def test_published_numbers_recompute():
    out = load_results(REPORT)
    sample = out[out.split.eq("test")]
    expected = pd.read_csv(REPORT / "scores.csv").query("split == 'test' and model == 'XGBoost'").iloc[0]
    assert len(sample) == expected.n
    assert sample.route.nunique() == 706
    assert scores(sample.actual, sample.forecast)["wmape"] == pytest.approx(expected.wmape, abs=1e-5)
    assert (sample.month + pd.offsets.MonthBegin() == sample.target).all()
    assert (sample.low90 <= sample.forecast).all() and (sample.high90 >= sample.forecast).all()


def test_fastapi():
    async def check():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            assert (await client.get("/health")).status_code == 200
            assert "EWR-SFO" in (await client.get("/routes")).json()
            reply = await client.get("/forecast/EWR-SFO?month=2025-07&change_pct=10")
            assert reply.status_code == 200 and reply.json()["actual"] == 67817
            assert (await client.get("/forecast/XXX-YYY?month=2025-07")).status_code == 404
            assert (await client.get("/forecast/EWR-SFO?month=2025-07&change_pct=500")).status_code == 422
    asyncio.run(check())


def test_fit_from_scratch(panel, tmp_path):
    tiny = panel[panel.route.isin(["EWR-SFO", "SFO-EWR", "ORD-SFO", "SFO-ORD"])]
    run(tiny, tmp_path, 1, 3, False, None)
    saved = load_results(tmp_path)
    assert saved.forecast.notna().all()
    assert saved.forecast_load.between(0, 1).all()


def test_streamlit():
    from streamlit.testing.v1 import AppTest
    ui = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
    assert not ui.exception
    ui.sidebar.radio[0].set_value("Mar – Aug 2026").run()
    assert not ui.exception
    ui.slider[0].set_value(10).run()
    assert not ui.exception
