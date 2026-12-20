"""Run with python -m streamlit run app.py from the repository root."""

import altair as alt
import pandas as pd
import streamlit as st

from route_lab import REPORT
from route_lab.measures import load_results, scores
from route_lab.planning import seat_check

st.set_page_config(page_title="United Route Lab", layout="wide", page_icon="✈")
st.caption("UNITED ROUTE LAB   /   INDEPENDENT STUDY   /   U.S. DOMESTIC OPERATIONS")
st.title("How busy will each route be next month?")
st.write("Compare monthly passenger forecasts with the traffic United actually carried. "
         "All dates below refer to the month being predicted.")

data = load_results(REPORT)
periods = {"Jan 2024 – Feb 2026": "test", "Mar – Aug 2026": "extension"}
with st.sidebar:
    st.header("Explore the backtest")
    period = st.radio("Target months", periods.keys())
    sample = data[data.split == periods[period]]
    routes = sorted(sample.route.unique())
    key = "EWR-SFO" if "EWR-SFO" in routes else routes[0]
    route = st.selectbox("Operating route", routes, index=routes.index(key))
    show_band = st.checkbox("Show calibrated range", value=True)
    st.divider()
    st.markdown("**Where the data comes from**")
    st.markdown("[BTS T-100 segments](https://www.transtats.bts.gov/tables.asp?QO_VQ=EED&QO_anzr=Nv4) · "
                "[Research paper](https://doi.org/10.1007/s44163-026-02300-1)")
    st.caption("UA as operating carrier. Regional partner flights have their own codes. "
               "Historical simulation using completed monthly figures, which are published later.")
rows = sample[sample.route == route].sort_values("target")
route_tab, network_tab, method_tab = st.tabs(["Route review", "Network results", "Method"])
with route_tab:
    st.subheader(route.replace("-", " → "))
    score = scores(rows.actual, rows.forecast)
    base = scores(rows.actual, rows.passengers)
    a, b, c = st.columns(3)
    a.metric("Passenger error · WMAPE", f"{score['wmape']:.2f}%",
             f"{score['wmape'] - base['wmape']:+.2f} points vs last month", delta_color="inverse")
    b.metric("Mean absolute error", f"{score['mae']:,.0f} passengers")
    c.metric("Months scored", len(rows))
    chart = alt.Chart(rows).encode(x=alt.X("target:T", title=None, axis=alt.Axis(format="%b %y")))
    band = chart.mark_area(color="#B6DFDB", opacity=.48).encode(
        y=alt.Y("low90:Q", title="Passengers"), y2="high90:Q")
    line = chart.transform_fold(["actual", "forecast"], as_=["Series", "Passengers"]).mark_line(
        point=True, strokeWidth=2.8).encode(
        y=alt.Y("Passengers:Q", scale=alt.Scale(zero=False)),
        color=alt.Color("Series:N", scale=alt.Scale(domain=["actual", "forecast"],
                        range=["#173F60", "#00877E"]), legend=alt.Legend(orient="top", title=None)),
        tooltip=[alt.Tooltip("target:T", format="%b %Y", title="Target"), "Series:N",
                 alt.Tooltip("Passengers:Q", format=",.0f")])
    st.altair_chart(((band + line) if show_band else line).properties(height=305), width="stretch")
    st.caption("The shaded band uses a common 90% calibration target across all routes. "
               "Only eligible observations are shown. Lines may connect nonconsecutive months.")
    st.subheader("Seat planning exercise")
    left, right = st.columns(2)
    choices = rows.target.dt.strftime("%Y-%m").tolist()
    chosen = left.selectbox("Review month", choices, index=len(choices) - 1)
    change = right.slider("Change from the previous month's seats (%)", -30, 30, 0)
    row = rows[rows.target.dt.strftime("%Y-%m") == chosen].iloc[0]
    plan = seat_check(row.forecast, row.seats, change)
    a, b, c, d = st.columns(4)
    a.metric("Forecast passengers", f"{row.forecast:,.0f}")
    b.metric("Actual passengers", f"{row.actual:,.0f}")
    c.metric("Independent load forecast", f"{row.forecast_load:.1%}")
    d.metric("Volume / scenario seats", f"{plan['volume_per_seat']:.1%}")
    st.info(f"{plan['scenario_seats']:,} hypothetical seats. At 85% utilization, "
            f"the same forecast volume calls for {plan['seats_at_target']:,} seats. "
            "A ratio above 100% flags a capacity mismatch. Passenger volume is held fixed.")
    st.download_button("Download this route", rows.to_csv(index=False), file_name=f"{route}.csv")
with network_tab:
    board = pd.read_csv(REPORT / "scores.csv")
    table = board[board.split.eq(periods[period])].drop(columns="split")
    st.subheader("Which forecast held up across routes?")
    st.caption("Each model is scored on the same route-months. WMAPE is expressed as a percentage.")
    st.dataframe(table.round(3), hide_index=True, width="stretch")
    months = sorted(sample.target.dt.strftime("%Y-%m").unique())
    when = st.selectbox("Network month", months, index=len(months)-1)
    month = sample[sample.target.dt.strftime("%Y-%m") == when].copy()
    month["miss"] = month.forecast - month.actual
    month["load_percent"] = month.forecast_load * 100
    st.write("Largest absolute misses first. A positive miss means the model predicted too many passengers.")
    st.dataframe(month.sort_values("miss", key=abs, ascending=False)[
        ["route", "forecast", "actual", "miss", "load_percent", "state"]].round(1),
        width="stretch", hide_index=True)
    st.download_button("Download this network month", month.to_csv(index=False), file_name=f"UA-{when}.csv")
with method_tab:
    st.subheader("What the model knew")
    st.write("Each prediction uses only the operating month and earlier observations. For example, "
             "February traffic is predicted using January results. The BTS publication delay means "
             "this is a retrospective experiment.")
    st.write("XGBoost learns passenger counts and load factor separately. A low flag is below 70% "
             "and a high flag is above 85%. The seat exercise uses a different denominator chosen by you.")
    st.write("The 2020–21 gap stays empty. Seasonal and moving-average benchmarks require exact calendar "
             "matches. Test scores cover established routes with service in the next month.")
    st.write("Passenger traffic is limited by seats supplied. These records cannot identify unserved "
             "demand, pricing effects or profit. Independent project with no airline affiliation.")
