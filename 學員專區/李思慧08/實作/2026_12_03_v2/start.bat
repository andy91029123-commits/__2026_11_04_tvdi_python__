@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto ready
py -3.12 -m venv .venv
if errorlevel 1 python -m venv .venv
if not exist ".venv\Scripts\python.exe" goto fail
:ready
set "P=.venv\Scripts\python.exe"
"%P%" -c "import sys; assert sys.version_info[:2] in [(3,12),(3,13)]" || goto fail
if exist ".venv\gbp-ready" goto run
"%P%" -m pip install -r requirements.txt || goto fail
"%P%" verify.py || goto fail
echo OK > ".venv\gbp-ready"
:run
"%P%" -m streamlit run streamlit_app.py --server.address localhost
if errorlevel 1 goto fail
exit /b 0
:fail
echo Setup or launch failed. Use 64-bit Python 3.12 and check your connection.
pause
exit /b 1
