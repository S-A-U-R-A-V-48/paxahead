@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  py -3.12 -m venv .venv || goto failed
)
".venv\Scripts\python.exe" -m pip install -r requirements-dev.txt || goto failed
".venv\Scripts\python.exe" -m pytest -q || goto failed
".venv\Scripts\python.exe" -m streamlit run app.py
exit /b %errorlevel%
:failed
echo Check the last error above, then see Windows_Guide.md for fixes.
pause
exit /b 1
