# United Route Lab | Windows and VS Code guide

Start with a prediction you can check. Open `docs/index.html` in a browser, choose EWR → SFO and select **July 2025**. United carried 67,817 passengers in this direction. The model predicted 71,702. Try the seat slider and watch which number changes. The whole report works offline.

The ZIP includes the prepared data, finished forecasts and dashboards. A regular CPU is enough. You only need the internet for package installation, optional data refresh and publishing. Use the project folder that contains `app.py`, `README.md` and `route_lab` for every command below.

## 1. Get your tools ready

1. Extract `united-route-lab.zip` with **Extract All**. Keep the inner folder named `united-route-lab` somewhere writable, for example `C:\Projects\united-route-lab`. Avoid working in the compressed preview.
2. Install [Python 3.12 for Windows](https://www.python.org/downloads/windows/) with the Python launcher, [VS Code](https://code.visualstudio.com/download) and [Git for Windows](https://git-scm.com/download/win). Use a 64-bit Python installation. [GitHub CLI](https://cli.github.com/) is optional and makes publishing easier.
3. In VS Code, choose **File → Open Folder** and open the inner folder. Install the Microsoft **Python**, **Python Debugger** and **Jupyter** extensions from the Extensions panel.
4. Choose **Terminal → New Terminal** and use **PowerShell**. Run each line separately. If a line fails, fix that error before continuing.

```powershell
Get-Location
Test-Path .\app.py
py -3.12 --version
git --version
```

Expect `True` and Python 3.12.x. If you installed Python using the new Python install manager and 3.12 is absent, run `py install 3.12`. With the classic launcher, use the installer linked above. Reopen VS Code after installing software.

## 2. Run the project

**Shortcut.** Open `start.cmd` from File Explorer or run `.\start.cmd`. It creates a virtual environment if needed, installs packages, runs tests and starts Streamlit. It does not publish anything. If you prefer to learn each command, use the manual steps below instead.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Expect **12 passing tests**. The app opens at [localhost:8501](http://localhost:8501) unless the terminal gives a different port. Stop a server with **Ctrl+C** or open another terminal before running more commands. No PowerShell activation or policy changes are necessary.

Press **Ctrl+Shift+P → Python: Select Interpreter → Enter interpreter path**, then select `.venv\Scripts\python.exe`. Open `Walkthrough.ipynb`, choose **Select Kernel → Python Environments** and select the same environment. Use **Shift+Enter** one cell at a time. The notebook has ten steps. If VS Code asks to install the Jupyter extension, install the Microsoft extension.

For debugging, open **Run and Debug** and select one of the four configurations. Press **F5** to start. Put a breakpoint in `route_lab/features.py` on the line that creates the seasonal forecast. For a June 2025 observation, inspect the July 2024 passenger count.

## 3. Train and check your own run

The first command trains a short practice model in `scratch/h1-quick`. The second trains the two full models and runs four comparisons using different feature groups. Full training replaces the local main report and writes local model files in `models`. The saved snapshot already runs without training.

```powershell
.\.venv\Scripts\python.exe -m route_lab.train --quick
.\.venv\Scripts\python.exe -m route_lab.train --experiments
.\.venv\Scripts\python.exe -m route_lab.forecast --as-of 2025-06 --route EWR-SFO
.\.venv\Scripts\python.exe -m route_lab.export
.\.venv\Scripts\python.exe -m pytest -q
```

The full one-month run should show about **12.10% test WMAPE** on **16,438** observations. Small numeric differences across machines are possible. If the row count changes, first compare dates and missing months. The app and API read scored results, so restart them after a new run. Only load model files you trained yourself.

For the four-month timing experiment, use the following commands. The seasonal forecast was stronger at this horizon. Read `README.md` for details.

```powershell
.\.venv\Scripts\python.exe -m route_lab.train --horizon 4 --out scratch/lag4
Get-Content .\scratch\lag4\scores.csv
Copy-Item .\scratch\lag4\scores.csv .\report\four_month_scores.csv
```

## 4. Run the seat exercise and API

```powershell
.\.venv\Scripts\python.exe -m route_lab.allocate --origin EWR --month 2025-07 --seats 1500
.\.venv\Scripts\python.exe -m uvicorn api:app --host 127.0.0.1 --port 8000
```

Open [API documentation](http://127.0.0.1:8000/docs). Expand **GET /forecast/{route}**, click **Try it out**, enter `EWR-SFO`, `2025-07` and `10`, then click **Execute**. In a second terminal you can request the same result.

```powershell
Invoke-RestMethod "http://127.0.0.1:8000/health"
Invoke-RestMethod "http://127.0.0.1:8000/forecast/EWR-SFO?month=2025-07&change_pct=10"
```

This API looks up recorded model predictions. The forecast command in section 3 performs inference from the saved model. The linear program distributes hypothetical seats, without assigning aircraft or estimating financial returns.

## 5. Optional download from the original monthly data

Skip this for your first run. The prepared 93,826-row table is already in `data`. To rebuild it from the public mirror, allow about 200 MB for downloads and additional space for the environment. Use a separate output to preserve the supplied snapshot.

```powershell
.\.venv\Scripts\python.exe -m route_lab.prepare --download --out scratch/rebuilt.parquet
.\.venv\Scripts\python.exe -m route_lab.train --panel scratch/rebuilt.parquet --out scratch/rebuilt
```

Historical releases can be revised. Compare `scratch/rebuilt.sources.json` against `data/united.sources.json`. The source, dates, manual CSV fallback and validation rules are described in `data/README.md`.

## 6. Create a GitHub repository

Choose a new empty name. The project ZIP excludes Git history, credentials, downloaded raw files, local models and virtual environments. Before publishing, inspect the staged files. Keep any private notes outside this folder. Use the name and email that you want attached to the commit. A verified GitHub no-reply email is fine.

```powershell
git init -b main
git config user.name "Your GitHub display name"
git config user.email "Your GitHub commit email"
git add .
git status --short
git diff --cached --stat
git commit -m "Forecast United passenger traffic and compare route baselines"
```

Choose **one** publishing method.

### Option A · GitHub CLI

```powershell
gh auth login
gh auth status
gh repo create united-route-lab --private --source=. --remote=origin --push
gh repo view --web
```

Sign in with the intended account using the browser prompt. The command above creates a private repository. If you have reviewed the files and want a public portfolio, substitute `--public` for `--private` before running the create command. A free personal account generally uses a public repository for Pages. Publishing a public site makes the displayed results accessible to others.

### Option B · GitHub website and Git

On [GitHub New](https://github.com/new), create an empty repository named `united-route-lab` in your chosen account. Leave the README, license and ignore-file boxes unchecked. Replace YOUR_USERNAME below. Authenticate in the browser when Git prompts you.

```powershell
git remote add origin https://github.com/YOUR_USERNAME/united-route-lab.git
git push -u origin main
```

Under **Actions → Forecast checks**, confirm the test job turns green. It checks the model on a small sample, the API, Streamlit and whether the exported report matches the data. Never paste a token into a Python file or commit it.

## 7. Publish the dashboard

### GitHub Pages · interactive HTML

1. In the GitHub repository, open **Settings → Pages**.
2. Under **Build and deployment**, select **Deploy from a branch**.
3. Choose `main` and `/docs`. Click **Save**. If Pages is unavailable, check repository visibility and plan eligibility, or use Streamlit below.
4. Watch the Pages deployment under **Actions**. Open the URL supplied by GitHub, usually `https://YOUR_USERNAME.github.io/united-route-lab/`.
5. Check EWR → SFO for July 2025, try the seat slider and download a CSV. The public page uses the main test period. It runs entirely in the browser.

### Streamlit Community Cloud · Python dashboard

1. Sign in at [share.streamlit.io](https://share.streamlit.io/) with GitHub and grant access to the repository you chose.
2. Click **Create app**, choose the existing GitHub repository option and select your repository. Set branch `main`, entry point `app.py`, and Python **3.12** in **Advanced settings**.
3. Click **Deploy**. The root `requirements.txt` installs the dashboard packages. The report is precomputed, so no training step, secrets or BTS download is necessary.
4. Open the generated URL in a signed-out browser if you intend to share it publicly. Confirm both date ranges work. Set the project URL under your GitHub repository’s **About** section.

GitHub Pages serves the HTML version. Streamlit hosts the Python interface. Neither one starts an ASGI server for FastAPI. To host the optional API, use a Python web service with build command `python -m pip install -r requirements-api.txt` and start command `python -m uvicorn api:app --host 0.0.0.0 --port $PORT` on a platform that supplies `PORT`. Choose Python 3.12. Verify `/health` and `/docs` on the assigned URL. Review the host’s price and access settings before creating a service.

## 8. Update the project

After you change and retrain the model, regenerate the static report. Update the README metrics if they change. Review the files before committing.

```powershell
.\.venv\Scripts\python.exe -m route_lab.export
.\.venv\Scripts\python.exe -m pytest -q
git status --short
git add report docs route_lab web README.md
git diff --cached --stat
git commit -m "Refresh route forecasts and validation results"
git push
```

## Troubleshooting

| Symptom | What to do |
|---|---|
| `app.py` is missing | Open the inner extracted folder and verify `Test-Path .\app.py`. |
| `py` is unavailable | Install the launcher or use `python -m venv .venv` after verifying `python --version` is 3.12.x. |
| PowerShell refuses activation | Use the explicit Python paths above. No execution policy change is needed. |
| `ModuleNotFoundError` | Run the install command from section 2 using the same interpreter as VS Code. |
| Notebook cannot import `route_lab` | Open the project root, choose the local kernel and restart it. |
| `XGBoost Library could not be loaded` | Verify 64-bit Python and install the Microsoft Visual C++ x64 runtime if the error names a missing runtime DLL. |
| Port 8501 is busy | Append `--server.port 8502` to the Streamlit command. |
| `remote origin already exists` | Run `git remote -v`. If it is your intended repository, use `git push -u origin main`. Otherwise stop and verify the destination. |
| Push rejected because remote has commits | Use a new empty repository or reconcile the histories. Avoid a force push. |
| Pages shows a 404 | Check that the branch is `main`, the folder is `/docs`, `index.html` is committed and the deployment succeeded. |
| The API returns 404 for a route | Check `/routes`, the direction, target month and whether that month has a full comparison history. |

Official references include [VS Code Python](https://code.visualstudio.com/docs/python/python-tutorial), [publishing local code to GitHub](https://docs.github.com/en/migrations/importing-source-code/using-the-command-line-to-import-source-code/adding-locally-hosted-code-to-github), [GitHub Pages settings](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site) and [Streamlit deployment](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy).
