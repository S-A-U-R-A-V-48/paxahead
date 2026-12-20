"""Build a self-contained GitHub Pages report. No web server or third-party JavaScript."""

import json

import pandas as pd

from . import REPORT, ROOT
from .measures import load_results


def export():
    df = load_results(REPORT)
    df = df[df.split.eq("test")].copy()
    months = sorted(df.target.dt.strftime("%Y-%m").unique())
    records = {}
    for name, rows in df.groupby("route"):
        # Month index, observed, predicted, previous seats, modeled load in basis points, prior traffic
        records[name] = [[months.index(r.target.strftime("%Y-%m")), int(r.actual),
                          round(r.forecast), int(r.seats), round(10000*r.forecast_load),
                          int(r.passengers)] for r in rows.itertuples()]
    board = pd.read_csv(REPORT / "scores.csv").query("split == 'test'")
    scores = dict(zip(board.model, board.wmape.round(2)))
    payload = dict(records=records, months=months, scores=scores, observations=len(df))
    html = (ROOT / "web/template.html").read_text(encoding="utf-8")
    html = html.replace("__BACKTEST__", json.dumps(payload, separators=(",", ":")).replace("<", r"\u003c"))
    (ROOT / "docs").mkdir(exist_ok=True)
    (ROOT / "docs/index.html").write_text(html, encoding="utf-8")
    print(f"Built docs/index.html for {len(records)} United routes.")


if __name__ == "__main__":
    export()
