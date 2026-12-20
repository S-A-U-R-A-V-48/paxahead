"""Fit a monthly passenger model and a separate seat utilization model."""

import argparse
import json
import math
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import ExtraTreesRegressor
from sklearn.impute import SimpleImputer
from sklearn.metrics import f1_score
from sklearn.preprocessing import OrdinalEncoder
from xgboost import XGBRegressor

from . import PANEL, REPORT, ROOT
from .features import CATEGORIES, build
from .measures import BASELINES, scores, utilization

SPLITS = {
    "train": ("2015-01", "2022-12"),
    "validation": ("2023-01", "2023-12"),
    "test": ("2024-01", "2026-02"),
    "extension": ("2026-03", "2026-08"),
}


def partitions(frame):
    # Score all benchmarks on the exact same United flights. A missing target is not zero.
    known = frame.dropna(subset=["actual", "actual_load"])
    result = {}
    for key, (start, end) in SPLITS.items():
        sample = known.loc[known.target.between(start, end)].copy()
        # Requiring the 12-month baseline for fitting would erase all of 2022 after the gap.
        if key != "train":
            sample = sample.dropna(subset=list(BASELINES.values()))
        result[key] = sample
    return result


def inputs(train, columns):
    """Learn the preprocessing and ranking from historical training rows only."""
    fill = SimpleImputer(strategy="median", keep_empty_features=True)
    numeric = fill.fit_transform(train[columns])
    ranker = ExtraTreesRegressor(n_estimators=60, max_depth=12, min_samples_leaf=5,
                                 random_state=42, n_jobs=2)
    ranker.fit(numeric, np.log1p(train.actual))
    ranks = pd.Series(ranker.feature_importances_, index=columns).sort_values(ascending=False)
    best = ranks.head(50).index.tolist()
    encoder = OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1)
    encoder.fit(train[CATEGORIES].astype(str))
    return dict(columns=columns, fill=fill, best=best, encoder=encoder), ranks


def transform(rows, prep):
    numeric = pd.DataFrame(prep["fill"].transform(rows[prep["columns"]]), columns=prep["columns"])
    categories = prep["encoder"].transform(rows[CATEGORIES].astype(str))
    return np.column_stack([numeric[prep["best"]], categories]).astype("float32")


def booster(trees):
    return XGBRegressor(n_estimators=trees, max_depth=7, learning_rate=.035, subsample=.9,
                        colsample_bytree=.9, reg_alpha=.05, reg_lambda=2, random_state=42,
                        tree_method="hist", n_jobs=3, objective="reg:squarederror")


def predict(models, frame):
    matrix = transform(frame, models["prep"])
    passengers = np.maximum(0, np.expm1(models["traffic"].predict(matrix)))
    load = np.clip(np.expm1(models["load"].predict(matrix)), 0, 1)
    return passengers, load


def forecast_rows(models, rows):
    cols = ["month", "target", "route", "passengers", "seats", "load",
            "other_seats", "seasonal", "passengers_avg12"]
    out = rows[cols].copy()
    out["forecast"], out["forecast_load"] = predict(models, rows)
    out["state"] = utilization(out.forecast_load)
    out["low90"] = np.maximum(0, out.forecast - models["width"])
    out["high90"] = out.forecast + models["width"]
    return out


def run(panel, out, horizon, trees, experiments, model_path):
    frame, groups = build(panel, horizon)
    sets = partitions(frame)
    train, valid = sets["train"], sets["validation"]
    if any(sets[key].empty for key in ("train", "validation", "test")):
        raise ValueError("Not enough contiguous monthly history for the scheduled splits.")
    print("Aligned rows", {k: len(v) for k, v in sets.items()}, flush=True)
    out.mkdir(exist_ok=True, parents=True)
    prep, ranks = inputs(train, groups["full"])
    ranks.rename_axis("feature").to_csv(out / "training_ranks.csv", header=["importance"])
    X = transform(train, prep)
    models = dict(prep=prep, horizon=horizon)
    for key, column in [("traffic", "actual"), ("load", "actual_load")]:
        print(f"Fitting {key} with {trees} trees", flush=True)
        models[key] = booster(trees).fit(X, np.log1p(train[column]))
    # Hold 2023 aside for a pooled absolute-error band. We measure coverage out of time.
    residuals = np.abs(valid.actual.to_numpy() - predict(models, valid)[0])
    index = min(len(valid), math.ceil(.90 * (len(valid) + 1))) - 1
    models["width"] = float(np.sort(residuals)[index])
    if model_path:
        model_path.parent.mkdir(exist_ok=True, parents=True)
        joblib.dump(models, model_path, compress=3)
    results, summaries, diagnostics = [], [], []
    for split in ("validation", "test", "extension"):
        rows = sets[split]
        if rows.empty:
            continue
        part = forecast_rows(models, rows)
        part["split"] = split
        part[["actual", "actual_load"]] = rows[["actual", "actual_load"]]
        for name, column in {**BASELINES, "XGBoost": "forecast"}.items():
            display = "Latest observed month" if column == "passengers" and horizon > 1 else name
            summaries.append(dict(split=split, model=display, **scores(part.actual, part[column])))
        actual_state = utilization(part.actual_load)
        diagnostics.append(dict(split=split, routes=part.route.nunique(),
            coverage=part.actual.between(part.low90, part.high90).mean(),
            load_mae_points=(part.actual_load - part.forecast_load).abs().mean() * 100,
            load_wmape=scores(part.actual_load, part.forecast_load)["wmape"],
            state_accuracy=(part.state == actual_state).mean(),
            state_macro_f1=f1_score(actual_state, part.state, average="macro")))
        if split != "validation":
            results.append(part)
    table = pd.DataFrame(summaries)
    print(table.round(3).to_string(index=False), flush=True)
    table.to_csv(out / "scores.csv", index=False)
    pd.DataFrame(diagnostics).to_csv(out / "diagnostics.csv", index=False)
    backtest = pd.concat(results).sort_values(["target", "route"])
    backtest.to_csv(out / "backtest.csv.gz", index=False, float_format="%.9g",
                    compression={"method": "gzip", "mtime": 0})
    latest = frame.loc[frame.month.eq(panel.month.max())].dropna(subset=list(BASELINES.values()))
    if not latest.empty:
        forecast_rows(models, latest).to_csv(out / "next.csv", index=False, float_format="%.9g")
    run_info = dict(horizon=horizon, trees=trees, months=panel.month.nunique(),
                    rows=len(panel), splits={k: len(v) for k, v in sets.items()},
                    training_features=prep["best"] + CATEGORIES, interval_half_width=models["width"])
    (out / "run.json").write_text(json.dumps(run_info, indent=2), encoding="utf-8")
    if experiments:
        # Keep every numeric feature within each nested group, so ranking cannot mask additions.
        checks = []
        for label, columns in groups.items():
            print("Checking family", label, flush=True)
            family = {**prep, "best": columns}
            model = booster(trees).fit(transform(train, family), np.log1p(train.actual))
            test = sets["test"]
            p = np.maximum(0, np.expm1(model.predict(transform(test, family))))
            checks.append(dict(family=label, features=len(columns) + len(CATEGORIES),
                               **scores(test.actual, p)))
        pd.DataFrame(checks).to_csv(out / "families.csv", index=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--panel", type=Path, default=PANEL)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--horizon", type=int, default=1, choices=[1, 3, 4, 6, 12])
    parser.add_argument("--quick", action="store_true", help="40 trees for a smoke test")
    parser.add_argument("--experiments", action="store_true", help="Run four feature-family tests")
    args = parser.parse_args()
    if args.out is None:
        args.out = REPORT if not args.quick and args.horizon == 1 else (
            ROOT / "scratch" / f"h{args.horizon}-{'quick' if args.quick else 'full'}")
    if args.out.resolve() == REPORT.resolve() and (args.horizon != 1 or args.quick):
        parser.error("Keep the dashboard report for the full one-month run. Use another --out folder.")
    path = ROOT / "models" / f"h{args.horizon}-{'quick' if args.quick else 'full'}.joblib"
    run(pd.read_parquet(args.panel), args.out, args.horizon,
        40 if args.quick else 900, args.experiments, path)


if __name__ == "__main__":
    main()
