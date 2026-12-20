# United Route Lab

**Can last month's operating figures improve next month's passenger forecast?** This project tests that question on domestic flights operated by United Airlines. It uses public T-100 data, two XGBoost regressors and three simple benchmarks. It is an independent portfolio project with no airline affiliation.

[Windows setup and deployment](Windows_Guide.md) · [Ten-step notebook](Walkthrough.ipynb) · [Data notes](data/README.md) · [Paper](https://doi.org/10.1007/s44163-026-02300-1)

## Start in one minute

Open `docs/index.html` locally in a web browser. Select **EWR → SFO** and **July 2025**. The forecast was 71,702 passengers. United carried 67,817. Repeating June’s 66,924 passengers would have been closer. Change the route to see whether that pattern holds elsewhere.

The dashboard includes all 706 eligible directions in the main test window. For the six additional months, the API and the full modeling workflow, see [Windows_Guide.md](Windows_Guide.md). On Windows, `start.cmd` sets up Python 3.12 and opens Streamlit if the Python launcher and runtime are already installed.

## What happened across the network?

For January 2024 through February 2026, 16,438 route-months had all four forecasts and recorded service. Each direction counts separately. WMAPE is 100 times total absolute error divided by total actual passengers. A lower number means less error.

| One-month method | WMAPE | MAE in passengers | RMSE | R² |
|---|---:|---:|---:|---:|
| XGBoost, 50 numeric features plus 5 identifiers | 12.10% | 1,612 | 2,244 | 0.963 |
| Repeat the last observed month | 13.16% | 1,754 | 2,625 | 0.950 |
| Same target month last year | 13.56% | 1,807 | 2,668 | 0.948 |
| Previous 12 months, averaged | 15.79% | 2,103 | 3,024 | 0.933 |

The model cut WMAPE by **1.06 percentage points**, an **8.05% relative reduction** versus repeating last month. From March through August 2026, the same frozen model scored 11.74% versus 12.82% for persistence on 3,896 additional observations. See [model scores](report/scores.csv).

The separate load-factor model missed by **4.87 percentage points** on average. Its utilization flags had **65.6% accuracy** and **0.563 macro-F1**. Below 70% is low, 70% through 85% is moderate and above 85% is high. The flags are a screening tool. Route margins, fares, passenger spill and customer responses to new capacity are unobserved.

### Two results worth discussing

- **Delay matters.** A second model used a four-month horizon to approximate the effect of older data. On its own 16,200 comparable rows, the seasonal benchmark scored 13.46% against XGBoost's 17.02%. This is a sensitivity check. A real deployment needs historical release dates and unrevised snapshots. [Four-month scores](report/four_month_scores.csv)
- **Additional variables helped unevenly.** A separate experiment retained all columns within each feature group. Passenger history and identifiers scored 12.08%. Adding capacity reached 11.72%, then competition reached 11.56%. Adding network variables moved the result to 11.60%. This comparison is exploratory. The 12.10% headline uses the prespecified feature-ranking approach. The strongest exploratory score still needs fresh evaluation. [Feature experiments](report/families.csv)

## Relationship to the paper

Based on M. Z. Younas and M. R. Younas, [Capacity and competition aware machine learning for airline route passenger traffic forecasting and operational decision support](https://doi.org/10.1007/s44163-026-02300-1), *Discover Artificial Intelligence* 6, 1660 (2026). The code is an independent United-specific adaptation. The paper’s multi-carrier score of 11.91% is a reference on a different sample.

| Decision | Implementation |
|---|---|
| Sample | Domestic US scheduled passenger segments. Compute competition across carriers, then focus on UA. The carrier identifier becomes constant and is omitted. |
| Eligibility | Require at least 24 observed months by the forecast origin. This avoids using the route’s future lifetime to select it. Missing months stay missing. |
| Timing | Exact calendar matching. Exclude 2020–21. Train on 24,210 labeled observations through 2022. Calibrate on 6,624 observations in 2023. Split by target month. |
| Features | 104 numeric candidates including 1, 2, 3, 6, 9 and 12 month lags and 3, 6 and 12 month histories. Use BTS city-market IDs for metro proxies. Train-only Extra Trees ranks the top 50. Five ordinal identifiers bring the total to 55. |
| Estimator | Fit two regressors to log1p of passenger counts and load factor. Each uses 900 trees, depth 7, learning rate 0.035, row and column subsampling 0.90, L1 0.05, L2 2 and seed 42. The load model shares the passenger feature shortlist. |
| Uncertainty | Pool absolute 2023 calibration errors. The empirical 90% band covered 90.61% of main test observations and 88.78% of extension observations. Dependence and drift limit coverage guarantees. |
| Differences | The paper reports a broader experimental suite. This version concentrates on the main regressions, simple baselines and feature comparisons. It derives screening flags from predicted load instead of fitting a separate classifier. |

The main split requires missing-target rows to be excluded. Performance is conditional on continued service. We do not know the future schedule, so a forecast for a discontinued route can be misleading. Training rows are allowed to have missing historical features and use training medians. Requiring every historical baseline in training would exclude the 2022 recovery because 2021 is absent. In a preliminary stricter training run, WMAPE was 11.58%. We retained 2022 in the documented method to cover the recovery. Treat the test as a historical comparison after development.

## Run with Python 3.12

Use the commands below in an activated virtual environment. Windows users can instead use the explicit interpreter paths in [the guide](Windows_Guide.md).

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
python -m streamlit run app.py
```

Run these from another terminal for the training and planning workflow.

```bash
python -m route_lab.train --quick
python -m route_lab.train --experiments
python -m route_lab.forecast --route EWR-SFO --as-of 2025-06
python -m route_lab.train --horizon 4 --out scratch/lag4
python -m route_lab.allocate --origin EWR --month 2025-07 --seats 1500
python -m route_lab.export
python -m uvicorn api:app --port 8000
```

The full training run writes models locally. They are excluded from Git. On a fresh checkout, the apps use the scored reports. For a new forecast, train once and then use the forecast command. The included data ends in August 2026. The September 2026 estimates in `report/next.csv` are a historical projection from that cutoff, with no scored September outcomes.

## Read the code in this order

| File | What to look for |
|---|---|
| [prepare.py](route_lab/prepare.py) | Why the other airlines are needed before filtering to UA |
| [features.py](route_lab/features.py) | Why April cannot fill a missing May and how a target gets its own date |
| [train.py](route_lab/train.py) | Which data the imputer, feature selector, encoder and models can see |
| [measures.py](route_lab/measures.py) | How absolute, squared and weighted errors answer different questions |
| [forecast.py](route_lab/forecast.py) | How to score a route with all future rows removed |
| [allocate.py](route_lab/allocate.py) | A linear program that assigns extra seats to high-pressure routes, capped by the gap to 85% utilization |
| [app.py](app.py) and [api.py](api.py) | Streamlit and FastAPI over the saved report |
| [export.py](route_lab/export.py) | How to rebuild a self-contained HTML file for GitHub Pages |
| [tests](tests/test_project.py) | Calendar gaps, target leakage, feature checks, model fitting, API and dashboard behavior |

The allocation example treats a seat as divisible across the departure airport’s routes in the monthly plan and rounds the solution to whole seats. It favors higher forecast-volume-to-prior-seat ratios. It lacks aircraft types, round trips, slot constraints, costs and fares. It cannot recommend an actual schedule or quantify profit.

## Sharing results responsibly

A concise portfolio description after you reproduce the run could read as follows.

> Adapted a published passenger forecasting approach to 706 United Airlines domestic routes. Evaluated 16,438 monthly forecasts, reducing weighted absolute percentage error from 13.16% to 12.10% versus last-month persistence. Built interactive route diagnostics and tested how a longer data delay changes the preferred model.

Use the numbers you actually reproduce. If your data vintage, code or sample changes, update this description and the metrics above.
#   p a x a h e a d  
 