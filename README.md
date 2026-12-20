# PaxAhead

**Passenger forecasting and seat planning for United Airlines’ domestic routes**

[Open the dashboard](https://s-a-u-r-a-v-48.github.io/paxahead/) · [Follow one forecast](Walkthrough.ipynb) · [Explore the data](data/README.md) · [View test runs](https://github.com/S-A-U-R-A-V-48/paxahead/actions/workflows/test.yml)

PaxAhead forecasts how many passengers United will carry on each domestic route next month and what share of its seats they’ll fill. It uses public U.S. flight records to compare XGBoost against three simple forecasts.

**The main finding** was that XGBoost reduced network-wide forecast error by **9.02%** compared with repeating last month’s passenger count. It beat that baseline on **374 of 706 routes**. That makes the choice of model worth checking route by route.

## When the simpler forecast wins

Open the [interactive dashboard](https://s-a-u-r-a-v-48.github.io/paxahead/) and select **Newark → San Francisco (EWR → SFO)**. Compare these two months.

| Target month | Actual passengers | Repeat last month | XGBoost forecast | Smaller absolute error |
|---|---:|---:|---:|---|
| March 2024 | 53,894 | 45,344 | 53,876 | XGBoost by 8,532 passengers |
| July 2025 | 67,817 | 66,924 | 70,731 | Last month by 2,021 passengers |

In March, the model came within 18 passengers of the actual count. In July, it overshot by 2,914. Across the entire test period for this direction, XGBoost recorded **5.44%** weighted error, compared with **8.30%** for the previous month.

Try the seat slider for July. It changes the number of seats while holding the forecast fixed. A second model estimates load factor, the share of seats filled. Its prediction stays fixed as you move the slider.

## Results

The main backtest covers **16,438 monthly forecasts** from January 2024 through February 2026. Each direction counts separately, and every method is scored on the same observations.

| One-month forecast | WMAPE ↓ | Mean absolute error ↓ | R² ↑ |
|---|---:|---:|---:|
| **XGBoost** | **11.97%** | **1,595 passengers** | **0.964** |
| Previous month | 13.16% | 1,754 passengers | 0.950 |
| Same month last year | 13.56% | 1,807 passengers | 0.948 |
| Trailing 12-month average | 15.79% | 2,103 passengers | 0.933 |

Weighted mean absolute percentage error (WMAPE) divides the sum of absolute forecast errors by the sum of actual passengers. The drop from 13.16% to 11.97% is **1.19 percentage points**, or **9.02% relative** using the unrounded scores. Counting route wins gives every direction equal weight, while network WMAPE gives busier routes more influence.

### What changed with the forecast horizon?

Four months ahead, the **same month last year** was a better guide. It scored 13.46% WMAPE against 17.17% for XGBoost on 16,200 comparable observations. This matters because public traffic data arrives with a delay. The one-month study assumes the previous month’s complete figures are already available.

The four-month experiment tests how performance changes with older inputs. Reconstructing a real-time forecast would also require the release dates and data revisions available at each decision point.

### How reliable were the forecasts?

- **Later months.** From March through August 2026, the frozen model scored 11.44% WMAPE on 3,896 more observations. Repeating the previous month scored 12.82%.
- **Seat utilization.** The load-factor model missed the actual share of occupied seats by 4.90 percentage points on average in the main test.
- **Uncertainty.** The 90% passenger prediction interval, calibrated on 2023 errors, contained 91.08% of actual counts in the main test. Individual routes can have different coverage.

[One-month scores](report/scores.csv) · [Four-month scores](report/four_month_scores.csv) · [Load and interval diagnostics](report/diagnostics.csv) · [Feature comparisons](report/families.csv)

## Run locally

The repository includes the prepared dataset and saved predictions. You can explore the dashboard without downloading raw files or retraining the models.

Use **Python 3.12**. On Windows, open PowerShell in the folder where you want to keep the project.

```powershell
git clone https://github.com/S-A-U-R-A-V-48/paxahead.git
cd paxahead
.\start.cmd
```

The launcher creates a virtual environment, installs dependencies, runs the tests and starts Streamlit. Open [localhost:8501](http://localhost:8501) or the address shown in the terminal.

<details>
<summary>Manual setup on macOS or Linux</summary>

```bash
git clone https://github.com/S-A-U-R-A-V-48/paxahead.git
cd paxahead
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pytest -q
python -m streamlit run app.py
```

</details>

### Reproduce the analysis

Run the commands below from the repository root with the virtual environment active. On Windows, you can replace `python` with `.\.venv\Scripts\python.exe`. Use a second terminal if Streamlit is running.

```bash
# Check the pipeline with a short training run
python -m route_lab.train --quick

# Train both full models and compare groups of features
python -m route_lab.train --experiments

# Predict July 2025 using records through June
python -m route_lab.forecast --route EWR-SFO --as-of 2025-06

# Compare a longer forecast horizon in a separate folder
python -m route_lab.train --horizon 4 --out scratch/lag4

# Rebuild the standalone HTML dashboard
python -m route_lab.export
```

The full one-month run refreshes the local `report/` files. Trained models stay in `models/` and are excluded from Git. The figures above use the [committed forecast results](report/backtest.csv.gz). Saved notebook outputs may reflect a different run. Run the notebook cells again to read the current reports.

### Try a seat allocation scenario

```bash
python -m route_lab.allocate --origin EWR --month 2025-07 --seats 1500
```

The [linear program](route_lab/allocate.py) distributes up to 1,500 hypothetical extra seats across eligible departures from Newark. It prioritizes routes with the highest forecast volume relative to prior seats. The model caps each allocation at the extra seats needed to bring forecast utilization down to 85%.

This exercise holds passenger volume fixed. It leaves out aircraft rotations, return flights, airport slots, fares and costs. The output is a planning scenario, and it cannot establish a revenue gain or a feasible flight schedule.

### Query a historical forecast

```bash
python -m uvicorn api:app --port 8000
```

Open the [FastAPI documentation](http://127.0.0.1:8000/docs) or try the [July 2025 EWR–SFO forecast with 10% more seats](http://127.0.0.1:8000/forecast/EWR-SFO?month=2025-07&change_pct=10). The API serves saved predictions. The forecast command above runs the trained model.

## Data and modeling decisions

| Step | Decision |
|---|---|
| Prepare the data | Aggregate public U.S. Bureau of Transportation Statistics T-100 segments into 93,826 United route-months from January 2015 through August 2026, excluding 2020–21. |
| Measure competition | Calculate carrier count, competing seats and seat concentration before filtering to United’s operating code, `UA`. Regional partners reporting under separate codes remain separate. |
| Build histories | Require 24 observed months by the forecast date. Match lags by calendar month so a missing month cannot silently become the preceding month. |
| Split by target date | Fit on 24,210 observations through 2022. Reserve 6,624 observations in 2023 for validation and interval calibration. Begin the main test in January 2024. |
| Train the models | Fit imputation, category encoding and feature ranking on training data only. Use 50 ranked numeric features and five identifiers in separate XGBoost models for passenger counts and load factor. |

The evaluation covers established routes that continued operating in the target month and had all comparison forecasts available. T-100 measures passengers who flew. It cannot tell us how many people wanted a seat but could not get one.

[Data sources and download instructions](data/README.md) · [Feature engineering](route_lab/features.py) · [Training pipeline](route_lab/train.py) · [Tests](tests/test_project.py)

## Research credit

PaxAhead adapts the calendar-based forecasting approach described by Muhammad Zeeshan Younas and Muhammad Rizwan Younas in [*Capacity and competition aware machine learning for airline route passenger traffic forecasting and operational decision support*](https://doi.org/10.1007/s44163-026-02300-1), *Discover Artificial Intelligence* 6, 1660 (2026).

This implementation focuses on United-operated U.S. domestic routes. It adds a four-month timing experiment, a constrained seat allocation exercise and an interactive route dashboard. All performance figures above come from this repository’s own backtests. The paper evaluates a broader set of carriers.

Independent portfolio project by [Saurav Sahu](https://github.com/S-A-U-R-A-V-48). No affiliation with United Airlines.
